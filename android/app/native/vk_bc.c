// PC textures on phone GPUs that cannot read them.
//
// The game's files from a PC emulator hold BC1..BC7 textures. Many phone GPUs lack some of these formats (the Pixel 10's reads BC1 to
// BC5, but neither BC6H nor BC7) and the game does not ask. This file sits between the game and libvulkan.so (hooks.c asks vk_bc_hook
// for every function name); it is the counterpart of vk_astc.c of the Windows loader and works the same way:
//
// - Images: a BC image that the GPU cannot read is created in another format, and its views follow it.
//     BC1, BC2, BC3, BC7 -> ASTC 4x4   BC4 -> R8   BC5 -> RG8   BC6H -> R11G11B10 float (signed: RGBA16 float)
// - Uploads: vkCmdCopyBufferToImage into such an image is recorded against a staging buffer of ours. The blocks are converted when
//   the command buffer is submitted, on several threads: until then the game may still be writing its own staging buffer.
// - To read that buffer we need its address, so buffers, their memory and its mapping are tracked. Memory stays mapped once the game
//   has mapped it.
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <sched.h>
#include <time.h>
#include <unistd.h>
#include "common.h"
#include "astc_enc.h"
#define BCDEC_STATIC
#define BCDEC_IMPLEMENTATION
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "bcdec.h"
#pragma GCC diagnostic pop

#define FUNCS(X) \
    X(CreateImage) X(DestroyImage) X(CreateImageView) X(CmdCopyBufferToImage) X(CmdCopyImage) X(MapMemory) \
    X(UnmapMemory) X(FreeMemory) X(BindBufferMemory) X(DestroyBuffer) X(AllocateCommandBuffers) \
    X(FreeCommandBuffers) X(BeginCommandBuffer) X(ResetCommandBuffer) X(ResetCommandPool) \
    X(DestroyCommandPool) X(CmdExecuteCommands) X(QueueSubmit) X(CreateBuffer) \
    X(GetBufferMemoryRequirements) X(AllocateMemory)
#define DECL(n) PFN_vk##n n;
static struct { FUNCS(DECL) } real;
static PFN_vkGetPhysicalDeviceFormatProperties real_format;
static PFN_vkGetPhysicalDeviceFormatProperties2 real_format2;
static PFN_vkGetPhysicalDeviceImageFormatProperties real_image_format;
static PFN_vkGetPhysicalDeviceFeatures real_features;
static PFN_vkGetPhysicalDeviceFeatures2 real_features2;
static PFN_vkGetPhysicalDeviceMemoryProperties real_memory;
static PFN_vkCreateDevice real_CreateDevice;
static PFN_vkCreateInstance real_CreateInstance;
static PFN_vkGetPhysicalDeviceProperties real_properties;
static PFN_vkBindBufferMemory2 real_BindBufferMemory2;
static PFN_vkGetInstanceProcAddr g_gipa;
static PFN_vkGetDeviceProcAddr g_gdpa;
void *vk_bc_hook(const char *name, void *fn);
static VkDevice g_dev;
static bool g_on;            // some BC format has to be converted
static uint32_t g_missing;   // which: bit (format - BC1_RGB_UNORM)
static int g_force = -1;     // for tests: LIGHTKEEPER_CONVERT=1 converts everything
static VkPhysicalDeviceMemoryProperties g_mem;
static pthread_rwlock_t g_lock = PTHREAD_RWLOCK_INITIALIZER;
#define LOCK() pthread_rwlock_wrlock(&g_lock)
#define SHARE() pthread_rwlock_rdlock(&g_lock)
#define UNLOCK() pthread_rwlock_unlock(&g_lock)

// ---- handle -> record ----
typedef struct { uint64_t key; void *val; } slot;
typedef struct { slot *s; size_t cap, used; } table;  // used counts tombstones (key set, val NULL)
static size_t slot_of(uint64_t k, size_t cap) { return (size_t)((k ^ k >> 29) * 0x9E3779B97F4A7C15ull >> 20) & (cap - 1); }
static void *get(const table *t, uint64_t k) {
    if (t->cap) for (size_t i = slot_of(k, t->cap); t->s[i].key; i = (i + 1) & (t->cap - 1)) if (t->s[i].key == k) return t->s[i].val;
    return NULL;
}
static void set(table *t, uint64_t k, void *v) {
    if ((t->used + 1) * 4 > t->cap * 3) {
        table n = { NULL, 256, 0 };
        size_t live = 0;
        for (size_t i = 0; i < t->cap; i++) live += t->s[i].val != NULL;
        while (n.cap < live * 4) n.cap *= 2;
        n.s = calloc(n.cap, sizeof *n.s);
        for (size_t i = 0; i < t->cap; i++) if (t->s[i].val) set(&n, t->s[i].key, t->s[i].val);
        free(t->s);
        *t = n;
    }
    size_t i = slot_of(k, t->cap);
    while (t->s[i].key && t->s[i].key != k) i = (i + 1) & (t->cap - 1);
    if (!t->s[i].key) t->used++;
    t->s[i] = (slot){ k, v };
}
static void *take(table *t, uint64_t k) {
    void *v = get(t, k);
    if (v) set(t, k, NULL);
    return v;
}
#define KEY(h) ((uint64_t)(uintptr_t)(h))

typedef struct { uint8_t bc; uint32_t w, h; } image;  // bc: 1..7, 8 for signed BC6H
typedef struct { VkDeviceMemory mem; VkDeviceSize off; } buffer;
typedef struct staging { struct staging *next; VkBuffer buf; VkDeviceMemory mem; uint8_t *ptr; VkDeviceSize size, used; } staging;
typedef struct {
    VkBuffer src; VkDeviceSize off;
    uint32_t row, rows;       // the source's row length and image height in texels
    uint32_t w, h, slices;
    uint8_t bc;
    uint8_t *dst;
} job;
typedef struct { VkCommandPool pool; job *jobs; int n, cap; staging *blocks; VkCommandBuffer *sub; int nsub; } command;
static table g_images, g_buffers, g_maps, g_cmds;
static staging *g_free;
static int g_nfree;

// ---- formats ----
enum { BC_FIRST = VK_FORMAT_BC1_RGB_UNORM_BLOCK, BC_LAST = VK_FORMAT_BC7_SRGB_BLOCK };
static const struct { uint8_t bc; VkFormat to; } g_map[BC_LAST - BC_FIRST + 1] = {
    { 1, VK_FORMAT_ASTC_4x4_UNORM_BLOCK }, { 1, VK_FORMAT_ASTC_4x4_SRGB_BLOCK },  // BC1 RGB
    { 1, VK_FORMAT_ASTC_4x4_UNORM_BLOCK }, { 1, VK_FORMAT_ASTC_4x4_SRGB_BLOCK },  // BC1 RGBA
    { 2, VK_FORMAT_ASTC_4x4_UNORM_BLOCK }, { 2, VK_FORMAT_ASTC_4x4_SRGB_BLOCK },
    { 3, VK_FORMAT_ASTC_4x4_UNORM_BLOCK }, { 3, VK_FORMAT_ASTC_4x4_SRGB_BLOCK },
    { 4, VK_FORMAT_R8_UNORM }, { 0, VK_FORMAT_UNDEFINED },                        // signed ones: nobody uses them
    { 5, VK_FORMAT_R8G8_UNORM }, { 0, VK_FORMAT_UNDEFINED },
    { 6, VK_FORMAT_B10G11R11_UFLOAT_PACK32 }, { 8, VK_FORMAT_R16G16B16A16_SFLOAT },
    { 7, VK_FORMAT_ASTC_4x4_UNORM_BLOCK }, { 7, VK_FORMAT_ASTC_4x4_SRGB_BLOCK },
};
static bool is_bc(VkFormat f) { return f >= BC_FIRST && f <= BC_LAST; }
static int converted(VkFormat f, VkFormat *to) {  // 0: the GPU takes it as it is
    if (!is_bc(f) || !(g_missing >> (f - BC_FIRST) & 1)) return 0;
    *to = g_map[f - BC_FIRST].to;
    return g_map[f - BC_FIRST].bc;
}
static uint32_t block_in(int bc) { return bc == 1 || bc == 4 ? 8 : 16; }
static uint32_t texel_out(int bc) { return bc == 4 ? 1 : bc == 5 ? 2 : bc == 6 ? 4 : bc == 8 ? 8 : 0; }  // 0: 16 bytes for a block
static void find_missing(VkPhysicalDevice pd) {
    static VkPhysicalDevice done;
    if (done == pd || !real_format) return;
    if (g_force < 0) g_force = getenv("LIGHTKEEPER_CONVERT") != NULL;
    uint32_t m = 0;
    VkFormatProperties p = { 0 };
    real_format(pd, VK_FORMAT_ASTC_4x4_UNORM_BLOCK, &p);
    bool astc = p.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT;
    for (int f = BC_FIRST; f <= BC_LAST; f++) {
        if (!g_map[f - BC_FIRST].bc) continue;
        p = (VkFormatProperties){ 0 };
        real_format(pd, (VkFormat)f, &p);
        if (g_force || !(p.optimalTilingFeatures & VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT)) m |= 1u << (f - BC_FIRST);
    }
    if (m && !astc) { LOGE("vulkan: this GPU reads neither BC nor ASTC textures"); m = 0; }
    g_missing = m;
    done = pd;
    LOGI("vulkan: PC texture formats that have to be converted: %#x", m);
}
static void offer(VkFormatProperties *p) {
    p->linearTilingFeatures = p->bufferFeatures = 0;
    p->optimalTilingFeatures &= VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT | VK_FORMAT_FEATURE_SAMPLED_IMAGE_FILTER_LINEAR_BIT |
                                VK_FORMAT_FEATURE_BLIT_SRC_BIT | VK_FORMAT_FEATURE_TRANSFER_SRC_BIT | VK_FORMAT_FEATURE_TRANSFER_DST_BIT;
}
static VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceFormatProperties(VkPhysicalDevice pd, VkFormat f, VkFormatProperties *out) {
    VkFormat to;
    find_missing(pd);
    if (!converted(f, &to)) { real_format(pd, f, out); return; }
    real_format(pd, to, out);
    offer(out);
}
static VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceFormatProperties2(VkPhysicalDevice pd, VkFormat f, VkFormatProperties2 *out) {
    VkFormat to;
    find_missing(pd);
    if (!converted(f, &to)) { real_format2(pd, f, out); return; }
    real_format2(pd, to, out);
    offer(&out->formatProperties);
}
static VKAPI_ATTR VkResult VKAPI_CALL h_GetPhysicalDeviceImageFormatProperties(VkPhysicalDevice pd, VkFormat f, VkImageType t, VkImageTiling tl,
                                                                              VkImageUsageFlags u, VkImageCreateFlags fl, VkImageFormatProperties *out) {
    VkFormat to;
    find_missing(pd);
    if (converted(f, &to)) { f = to; fl &= ~(VkImageCreateFlags)VK_IMAGE_CREATE_BLOCK_TEXEL_VIEW_COMPATIBLE_BIT; }
    return real_image_format(pd, f, t, tl, u, fl, out);
}
// The GPU's own answer is "no BC" already when a single format is missing. With us in between it has them all.
static VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceFeatures(VkPhysicalDevice pd, VkPhysicalDeviceFeatures *out) {
    real_features(pd, out);
    if (!out->textureCompressionBC) { find_missing(pd); LOGD("vulkan: the game is told that the GPU has BC textures"); }
    out->textureCompressionBC = VK_TRUE;
}
static VKAPI_ATTR void VKAPI_CALL h_GetPhysicalDeviceFeatures2(VkPhysicalDevice pd, VkPhysicalDeviceFeatures2 *out) {
    real_features2(pd, out);
    out->features.textureCompressionBC = VK_TRUE;
}

// ---- images and views ----
static VKAPI_ATTR VkResult VKAPI_CALL h_CreateImage(VkDevice dev, const VkImageCreateInfo *ci, const VkAllocationCallbacks *a, VkImage *out) {
    VkFormat to;
    int bc = g_on ? converted(ci->format, &to) : 0;
    if (!bc) return real.CreateImage(dev, ci, a, out);
    VkImageCreateInfo c = *ci;
    c.format = to;
    c.flags &= ~(VkImageCreateFlags)VK_IMAGE_CREATE_BLOCK_TEXEL_VIEW_COMPATIBLE_BIT;
    VkImageFormatListCreateInfo list = { VK_STRUCTURE_TYPE_IMAGE_FORMAT_LIST_CREATE_INFO };
    VkFormat formats[16];
    const VkImageFormatListCreateInfo *had = ci->pNext;
    if (had && had->sType == VK_STRUCTURE_TYPE_IMAGE_FORMAT_LIST_CREATE_INFO) {
        for (uint32_t i = 0; i < had->viewFormatCount && list.viewFormatCount < 16; i++) {
            formats[list.viewFormatCount] = had->pViewFormats[i];
            converted(had->pViewFormats[i], &formats[list.viewFormatCount++]);
        }
        list.pNext = had->pNext;
        list.pViewFormats = formats;
        c.pNext = &list;
    }
    VkResult r = real.CreateImage(dev, &c, a, out);
    static atomic_int n;
    if (atomic_fetch_add(&n, 1) == 0) LOGI("vulkan: the game's PC textures are converted for this GPU");
    if (r) LOGW("vulkan: BC%d image %ux%ux%u as format %d = %d", bc, ci->extent.width, ci->extent.height, ci->extent.depth, to, r);
    LOGD("vulkan: BC%d image %ux%ux%u, %u mips, %u layers, usage %#x, flags %#x = %d", bc, ci->extent.width, ci->extent.height, ci->extent.depth,
         ci->mipLevels, ci->arrayLayers, ci->usage, ci->flags, r);
    if (r == VK_SUCCESS) {
        image *im = malloc(sizeof *im);
        *im = (image){ (uint8_t)bc, ci->extent.width, ci->extent.height };
        LOCK();
        free(take(&g_images, KEY(*out)));
        set(&g_images, KEY(*out), im);
        UNLOCK();
    }
    return r;
}
static VKAPI_ATTR void VKAPI_CALL h_DestroyImage(VkDevice dev, VkImage img, const VkAllocationCallbacks *a) {
    if (g_on && img) {
        LOCK();
        free(take(&g_images, KEY(img)));
        UNLOCK();
    }
    real.DestroyImage(dev, img, a);
}
static bool find_image(VkImage img, image *out) {
    SHARE();
    const image *im = get(&g_images, KEY(img));
    if (im) *out = *im;
    UNLOCK();
    return im != NULL;
}
static VKAPI_ATTR VkResult VKAPI_CALL h_CreateImageView(VkDevice dev, const VkImageViewCreateInfo *ci, const VkAllocationCallbacks *a, VkImageView *out) {
    VkImageViewCreateInfo c = *ci;
    image im;
    if (g_on && converted(ci->format, &c.format) && find_image(ci->image, &im)) return real.CreateImageView(dev, &c, a, out);
    return real.CreateImageView(dev, ci, a, out);
}

// ---- where the game's staging data is ----
static void bound(VkBuffer b, VkDeviceMemory m, VkDeviceSize off) {
    buffer *rec = malloc(sizeof *rec);
    *rec = (buffer){ m, off };
    LOCK();
    free(take(&g_buffers, KEY(b)));
    set(&g_buffers, KEY(b), rec);
    UNLOCK();
}
static VKAPI_ATTR VkResult VKAPI_CALL h_BindBufferMemory(VkDevice dev, VkBuffer b, VkDeviceMemory m, VkDeviceSize off) {
    VkResult r = real.BindBufferMemory(dev, b, m, off);
    if (g_on && r == VK_SUCCESS) bound(b, m, off);
    return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL h_BindBufferMemory2(VkDevice dev, uint32_t n, const VkBindBufferMemoryInfo *bi) {
    VkResult r = real_BindBufferMemory2(dev, n, bi);
    if (g_on && r == VK_SUCCESS) for (uint32_t i = 0; i < n; i++) bound(bi[i].buffer, bi[i].memory, bi[i].memoryOffset);
    return r;
}
static VKAPI_ATTR void VKAPI_CALL h_DestroyBuffer(VkDevice dev, VkBuffer b, const VkAllocationCallbacks *a) {
    if (g_on && b) {
        LOCK();
        free(take(&g_buffers, KEY(b)));
        UNLOCK();
    }
    real.DestroyBuffer(dev, b, a);
}
static uint8_t *map_whole(VkDeviceMemory m, VkResult *r) {  // g_lock held exclusively
    uint8_t *p = get(&g_maps, KEY(m));
    *r = VK_SUCCESS;
    if (!p && !(*r = real.MapMemory(g_dev, m, 0, VK_WHOLE_SIZE, 0, (void **)&p))) set(&g_maps, KEY(m), p);
    return *r ? NULL : p;
}
static VKAPI_ATTR VkResult VKAPI_CALL h_MapMemory(VkDevice dev, VkDeviceMemory m, VkDeviceSize off, VkDeviceSize size, VkMemoryMapFlags flags, void **out) {
    if (!g_on) return real.MapMemory(dev, m, off, size, flags, out);
    VkResult r;
    LOCK();
    uint8_t *p = map_whole(m, &r);
    UNLOCK();
    if (p) *out = p + off;
    return r;
}
static VKAPI_ATTR void VKAPI_CALL h_UnmapMemory(VkDevice dev, VkDeviceMemory m) {
    if (!g_on) real.UnmapMemory(dev, m);  // otherwise it stays mapped until vkFreeMemory
}
static VKAPI_ATTR void VKAPI_CALL h_FreeMemory(VkDevice dev, VkDeviceMemory m, const VkAllocationCallbacks *a) {
    if (g_on && m) {
        LOCK();
        take(&g_maps, KEY(m));
        UNLOCK();
    }
    real.FreeMemory(dev, m, a);
}

// ---- our staging buffers, owned by a command buffer until it is reset ----
enum { BLOCK_SIZE = 16 << 20, KEEP_FREE = 4 };
static staging *new_block(VkDeviceSize size) {
    staging *s = calloc(1, sizeof *s);
    VkBufferCreateInfo bi = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO };
    bi.size = s->size = size;
    bi.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
    VkMemoryRequirements mr;
    if (real.CreateBuffer(g_dev, &bi, NULL, &s->buf)) { free(s); return NULL; }
    real.GetBufferMemoryRequirements(g_dev, s->buf, &mr);
    const VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    int type = -1;
    for (uint32_t i = 0; i < g_mem.memoryTypeCount && type < 0; i++)
        if ((mr.memoryTypeBits & 1u << i) && (g_mem.memoryTypes[i].propertyFlags & want) == want) type = (int)i;
    VkMemoryAllocateInfo ai = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO };
    ai.allocationSize = mr.size;
    ai.memoryTypeIndex = (uint32_t)type;
    if (type < 0 || real.AllocateMemory(g_dev, &ai, NULL, &s->mem) || real.BindBufferMemory(g_dev, s->buf, s->mem, 0) ||
        real.MapMemory(g_dev, s->mem, 0, VK_WHOLE_SIZE, 0, (void **)&s->ptr)) {
        real.DestroyBuffer(g_dev, s->buf, NULL);
        if (s->mem) real.FreeMemory(g_dev, s->mem, NULL);
        free(s);
        return NULL;
    }
    return s;
}
// g_lock is held in the next four functions.
static staging *reserve(command *c, VkDeviceSize size, VkDeviceSize *off) {
    size = (size + 15) & ~(VkDeviceSize)15;
    if (!c->blocks || c->blocks->used + size > c->blocks->size) {
        staging **p = &g_free, *s;
        while (*p && (*p)->size < size) p = &(*p)->next;
        if ((s = *p)) { *p = s->next; g_nfree--; }
        else if (!(s = new_block(size > BLOCK_SIZE ? size : BLOCK_SIZE))) return NULL;
        s->used = 0;
        s->next = c->blocks;
        c->blocks = s;
    }
    *off = c->blocks->used;
    c->blocks->used += size;
    return c->blocks;
}
static void release(command *c) {  // the command buffer is being reset: the GPU is done with it
    while (c->blocks) {
        staging *s = c->blocks;
        c->blocks = s->next;
        if (g_nfree < KEEP_FREE && s->size == BLOCK_SIZE) { s->next = g_free; g_free = s; g_nfree++; }
        else { real.DestroyBuffer(g_dev, s->buf, NULL); real.FreeMemory(g_dev, s->mem, NULL); free(s); }
    }
    c->n = c->nsub = 0;
}
static command *command_of(VkCommandBuffer cb) {
    command *c = get(&g_cmds, KEY(cb));
    if (!c) set(&g_cmds, KEY(cb), c = calloc(1, sizeof *c));
    return c;
}
static void drop(VkCommandBuffer cb) {
    command *c = take(&g_cmds, KEY(cb));
    if (c) { release(c); free(c->jobs); free(c->sub); free(c); }
}

static VKAPI_ATTR VkResult VKAPI_CALL h_AllocateCommandBuffers(VkDevice dev, const VkCommandBufferAllocateInfo *ai, VkCommandBuffer *out) {
    VkResult r = real.AllocateCommandBuffers(dev, ai, out);
    if (g_on && r == VK_SUCCESS) {
        LOCK();
        for (uint32_t i = 0; i < ai->commandBufferCount; i++) command_of(out[i])->pool = ai->commandPool;
        UNLOCK();
    }
    return r;
}
static VKAPI_ATTR void VKAPI_CALL h_FreeCommandBuffers(VkDevice dev, VkCommandPool pool, uint32_t n, const VkCommandBuffer *cb) {
    if (g_on) {
        LOCK();
        for (uint32_t i = 0; i < n; i++) if (cb[i]) drop(cb[i]);
        UNLOCK();
    }
    real.FreeCommandBuffers(dev, pool, n, cb);
}
static void reset(VkCommandBuffer cb) {
    LOCK();
    command *c = get(&g_cmds, KEY(cb));
    if (c) release(c);
    UNLOCK();
}
static VKAPI_ATTR VkResult VKAPI_CALL h_BeginCommandBuffer(VkCommandBuffer cb, const VkCommandBufferBeginInfo *bi) {
    if (g_on) reset(cb);
    return real.BeginCommandBuffer(cb, bi);
}
static VKAPI_ATTR VkResult VKAPI_CALL h_ResetCommandBuffer(VkCommandBuffer cb, VkCommandBufferResetFlags f) {
    if (g_on) reset(cb);
    return real.ResetCommandBuffer(cb, f);
}
static void each_of_pool(VkCommandPool pool, bool destroy) {
    LOCK();
    for (size_t i = 0; i < g_cmds.cap; i++) {
        command *c = g_cmds.s[i].val;
        if (!c || c->pool != pool) continue;
        release(c);
        if (destroy) { free(c->jobs); free(c->sub); free(c); g_cmds.s[i].val = NULL; }
    }
    UNLOCK();
}
static VKAPI_ATTR VkResult VKAPI_CALL h_ResetCommandPool(VkDevice dev, VkCommandPool pool, VkCommandPoolResetFlags f) {
    if (g_on) each_of_pool(pool, false);
    return real.ResetCommandPool(dev, pool, f);
}
static VKAPI_ATTR void VKAPI_CALL h_DestroyCommandPool(VkDevice dev, VkCommandPool pool, const VkAllocationCallbacks *a) {
    if (g_on && pool) each_of_pool(pool, true);
    real.DestroyCommandPool(dev, pool, a);
}
static VKAPI_ATTR void VKAPI_CALL h_CmdExecuteCommands(VkCommandBuffer cb, uint32_t n, const VkCommandBuffer *sub) {
    if (g_on) {
        LOCK();
        command *c = command_of(cb);
        c->sub = realloc(c->sub, (size_t)(c->nsub + (int)n) * sizeof *c->sub);
        for (uint32_t i = 0; i < n; i++) c->sub[c->nsub++] = sub[i];
        UNLOCK();
    }
    real.CmdExecuteCommands(cb, n, sub);
}

// ---- uploads ----
static uint32_t mip(uint32_t v, uint32_t level) { return v >> level ? v >> level : 1; }
static uint32_t up4(uint32_t v) { return (v + 3) / 4; }
static size_t slice_bytes(const job *j) {
    uint32_t t = texel_out(j->bc);
    return t ? (size_t)j->w * j->h * t : (size_t)up4(j->w) * up4(j->h) * 16;
}
static VKAPI_ATTR void VKAPI_CALL h_CmdCopyBufferToImage(VkCommandBuffer cb, VkBuffer src, VkImage dst, VkImageLayout layout, uint32_t n, const VkBufferImageCopy *rg) {
    image im;
    if (!g_on || !find_image(dst, &im)) { real.CmdCopyBufferToImage(cb, src, dst, layout, n, rg); return; }
    for (uint32_t i = 0; i < n; i++) {
        VkBufferImageCopy r = rg[i];
        uint32_t level = r.imageSubresource.mipLevel, mw = mip(im.w, level), mh = mip(im.h, level);
        if ((uint32_t)r.imageOffset.x >= mw || (uint32_t)r.imageOffset.y >= mh) continue;
        uint32_t left = mw - (uint32_t)r.imageOffset.x, top = mh - (uint32_t)r.imageOffset.y;
        job j = { src, r.bufferOffset, r.bufferRowLength ? r.bufferRowLength : r.imageExtent.width,
                  r.bufferImageHeight ? r.bufferImageHeight : r.imageExtent.height,
                  r.imageExtent.width < left ? r.imageExtent.width : left, r.imageExtent.height < top ? r.imageExtent.height : top,
                  r.imageExtent.depth * r.imageSubresource.layerCount, im.bc, NULL };
        VkDeviceSize off = 0;
        LOCK();
        command *c = command_of(cb);
        staging *s = reserve(c, slice_bytes(&j) * j.slices, &off);
        if (s) {
            j.dst = s->ptr + off;
            if (c->n == c->cap) c->jobs = realloc(c->jobs, (size_t)(c->cap = c->cap ? c->cap * 2 : 16) * sizeof *c->jobs);
            c->jobs[c->n++] = j;
        }
        UNLOCK();
        if (!s) { LOGE("vulkan: no staging memory for a %ux%u texture", j.w, j.h); continue; }
        r.bufferOffset = off;
        r.bufferRowLength = r.bufferImageHeight = 0;
        r.imageExtent.width = j.w; r.imageExtent.height = j.h;
        real.CmdCopyBufferToImage(cb, s->buf, dst, layout, 1, &r);
    }
}
// A copy between two converted images works as it is (offsets are in texels); one between a converted image and another kind would not.
static VKAPI_ATTR void VKAPI_CALL h_CmdCopyImage(VkCommandBuffer cb, VkImage src, VkImageLayout sl, VkImage dst, VkImageLayout dl, uint32_t n, const VkImageCopy *rg) {
    image a, b;
    if (g_on && find_image(src, &a) != find_image(dst, &b)) {
        static atomic_int k;
        if (atomic_fetch_add(&k, 1) < 5) LOGW("vulkan: vkCmdCopyImage between a converted BC image and another one skipped");
        return;
    }
    real.CmdCopyImage(cb, src, sl, dst, dl, n, rg);
}

typedef struct { const job *j; const uint8_t *src; uint32_t slice, y; } unit;  // one row of blocks
typedef struct { const unit *u; int n; atomic_int next, busy; } batch;

static pthread_key_t g_scratch;
static uint8_t *scratch(size_t n) {
    typedef struct { size_t cap; uint8_t p[]; } mem;
    mem *m = pthread_getspecific(g_scratch);
    if (!m || m->cap < n) { free(m); m = malloc(sizeof *m + n); m->cap = n; pthread_setspecific(g_scratch, m); }
    return m->p;
}
static uint32_t shorter(uint32_t half, int by, uint32_t max) { half = (half + (1u << by >> 1)) >> by; return half > max ? max : half; }  // half -> 11 or 10 bits
static void run_unit(const unit *u) {
    const job *j = u->j;
    uint32_t in = block_in(j->bc), t = texel_out(j->bc), blocks = up4(j->w), lines = j->h - u->y < 4 ? j->h - u->y : 4;
    size_t stride = (size_t)up4(j->row) * in;
    const uint8_t *from = u->src + (size_t)u->slice * up4(j->rows) * stride + (size_t)(u->y / 4) * stride;
    uint8_t *to = j->dst + u->slice * slice_bytes(j) + (t ? (size_t)u->y * j->w * t : (size_t)(u->y / 4) * blocks * 16);
    size_t out_bytes = t ? (size_t)lines * j->w * t : (size_t)blocks * 16;
    uint8_t *bc = scratch(blocks * in + 16 + out_bytes), *out = bc + ((blocks * in + 15) & ~15u);  // both ends are memory that is slow for the CPU
    memcpy(bc, from, blocks * in);
    if (!t) {
        uint8_t px[64];
        for (uint32_t b = 0; b < blocks; b++) {
            const uint8_t *s = bc + b * in;
            uint8_t *d = out + b * 16;
            if (b && !memcmp(s, s - in, in)) { memcpy(d, d - 16, 16); continue; }
            if (j->bc == 7) { if (astc_from_bc7_mode6(s, d)) continue; bcdec_bc7(s, px, 16); }
            else if (j->bc == 3) bcdec_bc3(s, px, 16);
            else if (j->bc == 2) bcdec_bc2(s, px, 16);
            else bcdec_bc1(s, px, 16);
            astc_encode_4x4(px, d);
        }
    } else {
        size_t line = (size_t)j->w * t;
        for (uint32_t b = 0; b < blocks; b++) {
            const uint8_t *s = bc + b * in;
            uint8_t px[4 * 4 * 8];
            uint16_t half[4 * 4 * 3];
            if (j->bc == 4) bcdec_bc4(s, px, 4);
            else if (j->bc == 5) bcdec_bc5(s, px, 8);
            else {
                bcdec_bc6h_half(s, half, 12, j->bc == 8);
                for (int i = 0; i < 16; i++) {
                    const uint16_t *h = half + 3 * i;
                    if (j->bc == 8) { uint16_t v[4] = { h[0], h[1], h[2], 0x3C00 }; memcpy(px + 8 * i, v, 8); }
                    else { uint32_t v = shorter(h[0], 4, 0x7BF) | shorter(h[1], 4, 0x7BF) << 11 | shorter(h[2], 5, 0x3DF) << 22; memcpy(px + 4 * i, &v, 4); }
                }
            }
            uint32_t wide = j->w - b * 4 < 4 ? j->w - b * 4 : 4;
            for (uint32_t y = 0; y < lines; y++) memcpy(out + y * line + (size_t)b * 4 * t, px + y * 4 * t, wide * t);
        }
    }
    memcpy(to, out, out_bytes);
}

// ---- the threads ----
static pthread_mutex_t g_pool_use = PTHREAD_MUTEX_INITIALIZER, g_pool = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_work = PTHREAD_COND_INITIALIZER, g_done = PTHREAD_COND_INITIALIZER;
static batch *g_batch;
static int g_workers;
static void drain(batch *b) { for (int i; (i = atomic_fetch_add(&b->next, 1)) < b->n;) run_unit(&b->u[i]); }
static void *worker(void *arg) {
    (void)arg;
    pthread_mutex_lock(&g_pool);
    for (;;) {
        batch *b = g_batch;
        if (!b || atomic_load(&b->next) >= b->n) { pthread_cond_wait(&g_work, &g_pool); continue; }
        atomic_fetch_add(&b->busy, 1);
        pthread_mutex_unlock(&g_pool);
        drain(b);
        pthread_mutex_lock(&g_pool);
        if (atomic_fetch_sub(&b->busy, 1) == 1) pthread_cond_signal(&g_done);
    }
    return NULL;
}
static void convert(const unit *u, int n) {
    batch b = { u, n, 0, 0 };
    bool shared = n > 2 && pthread_mutex_trylock(&g_pool_use) == 0;  // another thread is at it: this one works alone
    if (shared) {
        pthread_mutex_lock(&g_pool);
        if (!g_workers) {
            int cpus = (int)sysconf(_SC_NPROCESSORS_CONF), want = cpus - 2 < 1 ? 1 : cpus - 2 > 6 ? 6 : cpus - 2;
            for (int i = 0; i < want; i++) { pthread_t t; if (!pthread_create(&t, NULL, worker, NULL)) { pthread_detach(t); g_workers++; } }
        }
        g_batch = &b;
        pthread_cond_broadcast(&g_work);
        pthread_mutex_unlock(&g_pool);
    }
    drain(&b);
    if (shared) {
        pthread_mutex_lock(&g_pool);
        g_batch = NULL;
        while (atomic_load(&b.busy)) pthread_cond_wait(&g_done, &g_pool);
        pthread_mutex_unlock(&g_pool);
        pthread_mutex_unlock(&g_pool_use);
    }
}
typedef struct { unit *u; int n, cap; uint64_t texels; } list;
static void collect(VkCommandBuffer cb, list *l, int depth) {  // g_lock held
    const command *c = get(&g_cmds, KEY(cb));
    if (!c) return;
    for (int i = 0; i < c->n; i++) {
        const job *j = &c->jobs[i];
        const buffer *b = get(&g_buffers, KEY(j->src));
        VkResult r = VK_SUCCESS;
        uint8_t *base = b ? map_whole(b->mem, &r) : NULL;
        if (!base) {
            static atomic_int k;
            if (atomic_fetch_add(&k, 1) < 10) LOGW("vulkan: cannot read the staging buffer of a %ux%u texture (%d)", j->w, j->h, r);
            continue;
        }
        for (uint32_t s = 0; s < j->slices; s++)
            for (uint32_t y = 0; y < j->h; y += 4) {
                if (l->n == l->cap) l->u = realloc(l->u, (size_t)(l->cap = l->cap ? l->cap * 2 : 256) * sizeof *l->u);
                l->u[l->n++] = (unit){ j, base + b->off + j->off, s, y };
            }
        l->texels += (uint64_t)j->w * j->h * j->slices;
    }
    if (depth < 2) for (int i = 0; i < c->nsub; i++) collect(c->sub[i], l, depth + 1);
}
static int64_t now_us(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000ll + t.tv_nsec / 1000; }
static VKAPI_ATTR VkResult VKAPI_CALL h_QueueSubmit(VkQueue q, uint32_t n, const VkSubmitInfo *si, VkFence fence) {
    if (g_on) {
        list l = { 0 };
        LOCK();
        for (uint32_t i = 0; i < n; i++)
            for (uint32_t k = 0; k < si[i].commandBufferCount; k++) collect(si[i].pCommandBuffers[k], &l, 0);
        UNLOCK();
        if (l.n) {  // the command buffers cannot be reset while they are being submitted: no lock needed
            int64_t t0 = now_us();
            convert(l.u, l.n);
            free(l.u);
            static _Atomic int64_t total, time;
            static atomic_int submits;
            int64_t took = now_us() - t0, sum = atomic_fetch_add(&total, (int64_t)l.texels) + (int64_t)l.texels, us = atomic_fetch_add(&time, took) + took;
            int k = atomic_fetch_add(&submits, 1) + 1;
            if (!(k & (k - 1))) LOGI("vulkan: %d texture uploads converted, %.0f million texels in %.2f s", k, (double)sum / 1e6, (double)us / 1e6);
        }
    }
    return real.QueueSubmit(q, n, si, fence);
}

// ---- pictures shown, for the line at the bottom of the screen (Overlay.java) ----
atomic_uint g_frames;
static PFN_vkQueuePresentKHR real_present;
static VKAPI_ATTR VkResult VKAPI_CALL h_QueuePresentKHR(VkQueue q, const VkPresentInfoKHR *i) { g_frames++; return real_present(q, i); }

// ---- the device ----
static VKAPI_ATTR VkResult VKAPI_CALL h_CreateInstance(const VkInstanceCreateInfo *ci, const VkAllocationCallbacks *a, VkInstance *out) {
    VkResult r = real_CreateInstance(ci, a, out);
    const VkApplicationInfo *ai = ci->pApplicationInfo;
    LOGI("vulkan: vkCreateInstance(api %u.%u, %u extensions, %u layers) = %d", ai ? VK_API_VERSION_MAJOR(ai->apiVersion) : 1,
         ai ? VK_API_VERSION_MINOR(ai->apiVersion) : 0, ci->enabledExtensionCount, ci->enabledLayerCount, r);
    if (r == VK_SUCCESS) {
#define FROM(v, n) v = (PFN_vk##n)g_gipa(*out, "vk" #n);
        FROM(real_format, GetPhysicalDeviceFormatProperties)
        FROM(real_format2, GetPhysicalDeviceFormatProperties2)
        FROM(real_image_format, GetPhysicalDeviceImageFormatProperties)
        FROM(real_features, GetPhysicalDeviceFeatures)
        FROM(real_features2, GetPhysicalDeviceFeatures2)
        FROM(real_memory, GetPhysicalDeviceMemoryProperties)
        FROM(real_properties, GetPhysicalDeviceProperties)
        FROM(real_CreateDevice, CreateDevice)
        FROM(g_gdpa, GetDeviceProcAddr)
    }
    return r;
}
static VKAPI_ATTR VkResult VKAPI_CALL h_CreateDevice(VkPhysicalDevice pd, const VkDeviceCreateInfo *ci, const VkAllocationCallbacks *a, VkDevice *out) {
    VkPhysicalDeviceProperties p = { 0 };
    VkPhysicalDeviceFeatures has = { 0 }, on;
    real_properties(pd, &p);
    LOGI("vulkan: %s, Vulkan %u.%u.%u, driver %#x, vendor %#x, device %#x", p.deviceName, VK_API_VERSION_MAJOR(p.apiVersion), VK_API_VERSION_MINOR(p.apiVersion),
         VK_API_VERSION_PATCH(p.apiVersion), p.driverVersion, p.vendorID, p.deviceID);
    find_missing(pd);
    real_features(pd, &has);
    // We said that the GPU has BC textures: the driver must not be asked for them if it says no.
    VkDeviceCreateInfo c = *ci;
    VkPhysicalDeviceFeatures2 *f2 = NULL;
    VkBool32 asked = VK_FALSE;
    if (!has.textureCompressionBC) {
        if (ci->pEnabledFeatures) { on = *ci->pEnabledFeatures; on.textureCompressionBC = VK_FALSE; c.pEnabledFeatures = &on; }
        for (VkBaseOutStructure *s = (VkBaseOutStructure *)ci->pNext; s; s = s->pNext)
            if (s->sType == VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2) { f2 = (void *)s; asked = f2->features.textureCompressionBC; f2->features.textureCompressionBC = VK_FALSE; }
    }
    VkResult r = real_CreateDevice(pd, &c, a, out);
    if (f2) f2->features.textureCompressionBC = asked;
    LOGI("vulkan: vkCreateDevice = %d (the driver %s BC textures)", r, has.textureCompressionBC ? "offers" : "does not offer");
    if (r) return r;
    for (uint32_t i = 0; i < ci->enabledExtensionCount; i++) LOGD("vulkan:   device extension %s", ci->ppEnabledExtensionNames[i]);
#define LOAD(n) real.n = (PFN_vk##n)g_gdpa(*out, "vk" #n);
    FUNCS(LOAD)
    real_BindBufferMemory2 = (PFN_vkBindBufferMemory2)g_gdpa(*out, "vkBindBufferMemory2");
    if (!real_BindBufferMemory2) real_BindBufferMemory2 = (PFN_vkBindBufferMemory2)g_gdpa(*out, "vkBindBufferMemory2KHR");
    real_memory(pd, &g_mem);
    g_dev = *out;
    static bool ready;
    if (g_missing && !ready) { astc_enc_init(); pthread_key_create(&g_scratch, free); ready = true; }
    g_on = g_missing != 0;
    return r;
}

// ---- finding functions ----
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL h_GetInstanceProcAddr(VkInstance i, const char *name) {
    PFN_vkVoidFunction f = g_gipa(i, name);
    return f ? (PFN_vkVoidFunction)vk_bc_hook(name, (void *)f) : f;
}
static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL h_GetDeviceProcAddr(VkDevice d, const char *name) {
    PFN_vkVoidFunction f = g_gdpa(d, name);
    return f ? (PFN_vkVoidFunction)vk_bc_hook(name, (void *)f) : f;
}
// What the game gets for a function of libvulkan.so
void *vk_bc_hook(const char *name, void *fn) {
#define HOOK(n) { "vk" #n, (void *)h_##n, (void **)&real.n }
#define HOOK_AS(n, m, v) { "vk" #n, (void *)h_##m, (void **)&v }
    static const struct { const char *name; void *fn; void **keep; } hooks[] = {
        HOOK_AS(GetInstanceProcAddr, GetInstanceProcAddr, g_gipa), HOOK_AS(GetDeviceProcAddr, GetDeviceProcAddr, g_gdpa),
        HOOK_AS(CreateInstance, CreateInstance, real_CreateInstance), HOOK_AS(CreateDevice, CreateDevice, real_CreateDevice),
        HOOK_AS(GetPhysicalDeviceFormatProperties, GetPhysicalDeviceFormatProperties, real_format),
        HOOK_AS(GetPhysicalDeviceFormatProperties2, GetPhysicalDeviceFormatProperties2, real_format2),
        HOOK_AS(GetPhysicalDeviceFormatProperties2KHR, GetPhysicalDeviceFormatProperties2, real_format2),
        HOOK_AS(GetPhysicalDeviceImageFormatProperties, GetPhysicalDeviceImageFormatProperties, real_image_format),
        HOOK_AS(GetPhysicalDeviceFeatures, GetPhysicalDeviceFeatures, real_features),
        HOOK_AS(GetPhysicalDeviceFeatures2, GetPhysicalDeviceFeatures2, real_features2),
        HOOK_AS(GetPhysicalDeviceFeatures2KHR, GetPhysicalDeviceFeatures2, real_features2),
        HOOK_AS(BindBufferMemory2, BindBufferMemory2, real_BindBufferMemory2), HOOK_AS(BindBufferMemory2KHR, BindBufferMemory2, real_BindBufferMemory2),
        HOOK(CreateImage), HOOK(DestroyImage), HOOK(CreateImageView), HOOK(CmdCopyBufferToImage), HOOK(CmdCopyImage), HOOK(MapMemory),
        HOOK(UnmapMemory), HOOK(FreeMemory), HOOK(BindBufferMemory), HOOK(DestroyBuffer), HOOK(AllocateCommandBuffers),
        HOOK(FreeCommandBuffers), HOOK(BeginCommandBuffer), HOOK(ResetCommandBuffer), HOOK(ResetCommandPool), HOOK(DestroyCommandPool),
        HOOK(CmdExecuteCommands), HOOK(QueueSubmit), HOOK_AS(QueuePresentKHR, QueuePresentKHR, real_present),
    };
    // Ways past the functions above. The game is not known to use them; the log tells if it asks.
    static const char *const past[] = { "vkQueueSubmit2", "vkQueueSubmit2KHR", "vkCmdCopyBufferToImage2", "vkCmdCopyBufferToImage2KHR", "vkCopyMemoryToImageEXT",
                                        "vkMapMemory2KHR", "vkCmdCopyImage2KHR", "vkQueueBindSparse", "vkGetDeviceImageMemoryRequirements" };
    for (size_t i = 0; i < sizeof hooks / sizeof *hooks; i++) {
        if (strcmp(hooks[i].name, name)) continue;
        if (!*hooks[i].keep) *hooks[i].keep = fn;
        return hooks[i].fn;
    }
    for (size_t i = 0; i < sizeof past / sizeof *past; i++) if (!strcmp(past[i], name)) LOGI("vulkan: the game asks for %s", name);
    return fn;
}
