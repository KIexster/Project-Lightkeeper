# Copies your own Destiny Rising out of MuMu Player, with tools/mumudump.py. MuMu is only read, never changed.
import glob, os, re, shutil, string, subprocess, sys
from common import ROOT, ask, running, stop, title

GB = 1 << 30
KNOWN = '1.3.61482375'  # the version of the game that the project was made with


def registry_folders():
    try: import winreg
    except ImportError: return
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for base in (r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall', r'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'):
            try: key = winreg.OpenKey(hive, base)
            except OSError: continue
            for i in range(winreg.QueryInfoKey(key)[0]):
                name = winreg.EnumKey(key, i)
                if 'mumu' not in name.lower(): continue
                with winreg.OpenKey(key, name) as sub:
                    for value in ('InstallLocation', 'UninstallString', 'DisplayIcon'):
                        try: text = str(winreg.QueryValueEx(sub, value)[0])
                        except OSError: continue
                        found = re.search(r'[A-Za-z]:\\[^"*?<>|]*', text)
                        if found:
                            folder = found[0].split(',')[0].rstrip('\\ ')
                            yield os.path.dirname(folder) if os.path.splitext(folder)[1] else folder


def phones(folder):
    """The virtual phones (vms/*/data.vdi) in a folder, its parent, or up to two folders below."""
    out = []
    for top in (folder, os.path.dirname(folder)):
        if len(top.rstrip('\\/')) < 3: continue  # a whole disk takes too long
        for depth in range(3): out += glob.glob(os.path.join(glob.escape(top), *['*'] * depth, 'vms', '*', 'data.vdi'))
        if out: break
    return out


def find_mumu():
    folders = list(registry_folders())
    for letter in string.ascii_uppercase:
        disk = letter + ':\\'
        if not os.path.isdir(disk): continue
        for where in (r'Program Files\Netease', r'Program Files', r'Program Files (x86)', 'Games', ''):
            folders += [f for f in glob.glob(os.path.join(disk, where, '*')) if re.search('mumu|netease', os.path.basename(f), re.I) and os.path.isdir(f)]
    images = {}
    for folder in folders:
        for image in phones(folder): images[os.path.normcase(os.path.abspath(image))] = image
    return sorted(images.values(), key=os.path.getmtime, reverse=True)


def main():
    title('Checking your PC')
    print('folder:', ROOT)
    if 'onedrive' in ROOT.lower(): stop('this folder is inside OneDrive, which would try to upload 20 GB of game files. Move it somewhere else, such as C:\\Lightkeeper.')
    free = shutil.disk_usage(ROOT).free
    print(f'free space on this disk: {free / GB:.0f} GB')
    if free < 30 * GB and not os.path.isfile(os.path.join(ROOT, 'dump', 'apk', 'base.apk')):
        stop('the copy of the game needs about 25 GB. Free up some space, or move this folder to a disk that has it.')

    title('MuMu Player')
    while names := [n for n in running('MuMu') if 'svc' not in n.lower() and 'service' not in n.lower()]:
        print('MuMu is still running:', ', '.join(names))
        if ask('Close it completely, then press Enter (or type SKIP to go on anyway): ').upper() == 'SKIP': break
    images = find_mumu()
    if not images:
        where = ask('MuMu Player was not found. Paste the folder it is installed in, then press Enter: ').strip('" ')
        images = phones(where) if where else []
        if not images: stop('there is no virtual phone (vms\\...\\data.vdi) in that folder.')

    title('Copying the game (about 20 GB, this can take a while)')
    for image in images:
        print('looking in', image, flush=True)
        run = subprocess.Popen([sys.executable, '-I', '-X', 'utf8', os.path.join(ROOT, 'tools', 'mumudump.py'), image], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', bufsize=1)
        said = []
        for line in run.stdout:
            print('  ' + line, end='', flush=True)
            said.append(line)
        said = ''.join(said)
        if run.wait() == 0: break
        if 'not installed in MuMu' not in said: stop('the game could not be copied, see the message above.')
    else: stop('Destiny Rising was not found in any of MuMu\'s phones.')
    version = re.search(r'game:\s+(\d[\d.]+)', said)
    if version and version[1] != KNOWN:
        print(f'\nNOTE: your game is version {version[1]}. The project was made with {KNOWN}, so yours may not start.')
    if 'NOTE:' in said: print('\nPlease read the NOTE lines above: something in MuMu needs attention first, and then this step again.')

    title('Optional downloads that your copy does not have')
    subprocess.run([sys.executable, '-I', '-X', 'utf8', os.path.join(ROOT, 'tools', 'packs.py')])
    print('\nTo get any of these, download them inside the game in MuMu before the servers close on 21 February 2027, and run this step again.')

    print('\nDONE. Next: open lightkeeper.exe, press Prepare once, and then Play.')


if __name__ == '__main__': main()
