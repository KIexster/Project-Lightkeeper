"""A small Android sysroot for clang: the headers of bionic and libraries with only the names, made from bionic's own symbol lists."""
import os, re, subprocess, sys
WORK=os.environ['LK_WORK']; HERE=os.path.dirname(os.path.abspath(__file__)); B=WORK+'/bionic/libc'
ARCH={'arm64':('aarch64-linux-android29','arm64'),'x86_64':('x86_64-linux-android29','x86')}
def late(tags):  # a section of names that came after Android 10
    v=re.search(r'introduced=(\w+)',tags)
    return bool(v) and (not v[1].isdigit() or int(v[1])>29)
def names(path, arch):
    out=[]; skip=False
    for line in open(path):
        s=line.strip()
        m=re.match(r'^(\w+) \{(.*)$', s)
        if m: skip=('PRIVATE' in m[1] or 'DEPRECATED' in m[1] or 'PLATFORM' in m[1]) or late(m[2]); continue
        if skip or not s or s[0] in '#}': continue
        m=re.match(r'^([A-Za-z_]\w*);\s*(#.*)?$', s)
        if not m: continue
        tags=(m[2] or '#').split()
        arches={t for t in tags if t in('arm','arm64','x86','x86_64','riscv64')}
        if arches and arch not in arches: continue
        intro=[t for t in tags if re.match(r'introduced(-%s)?='%arch,t)]
        if any('platform-only' in t or 'apex' in t for t in tags): continue
        if intro:
            v=intro[-1].split('=')[1]
            if v.isdigit() and int(v)>29 or not v.isdigit(): continue
        out.append((m[1],'var' in tags))
    return out
def build(arch):
    tgt,ka=ARCH[arch]; d=f'{WORK}/sysroot/{arch}'; os.makedirs(d,exist_ok=True)
    libs={'c':names(B+'/libc.map.txt',arch),'m':names(WORK+'/bionic/libm/libm.map.txt',arch),'dl':names(WORK+'/bionic/libdl/libdl.map.txt',arch)}
    libs['log']=[(n,0) for n in ('__android_log_print','__android_log_write','__android_log_vprint')]
    libs['android']=[(n,0) for n in open(HERE+'/libandroid.txt').read().split()]+[('ANativeWindow_acquire',0),('AAssetManager_openDir',0),('AAsset_getLength64',0),('AAsset_seek64',0)]
    for l,ns in libs.items():
        s=''.join(f'.globl {n}\n.type {n},{"%object" if v else "%function"}\n{n}: .quad 0\n.size {n},8\n' for n,v in ns)
        open(f'{d}/{l}.s','w').write('.data\n'+s)
        subprocess.run(['clang','--target='+tgt,'-c',f'{d}/{l}.s','-o',f'{d}/{l}.o'],check=True)
        subprocess.run(['ld.lld','-shared','-soname',f'lib{l}.so','-o',f'{d}/lib{l}.so',f'{d}/{l}.o'],check=True)
    print(arch,{k:len(v) for k,v in libs.items()})
for a in ARCH: build(a)
