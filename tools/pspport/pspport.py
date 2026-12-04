#!/usr/bin/env python3
"""pspport: build a native PC port of any PSP game from its disc files, with the same steps for every game.

usage: python tools/pspport/pspport.py <step> [--port DIR] [--jobs N] [--force]

A port folder holds game_files/ (the UMD, copied and checked by the launcher). Everything generated goes to
<port>/build. Steps (each skips itself when its output exists; --force redoes it):
  tools      build psp_recomp / psp_analyze once for the whole repository (.local/pspport/fw)
  decrypt    game_files/PSP_GAME/SYSDIR/EBOOT.BIN -> build/EBOOT.dec (pspdecrypt, downloaded and compiled on this PC;
             an EBOOT that is already a plain ELF is copied)
  translate  psp_recomp --auto: the executable as C++ (build/gen)
  ffmpeg     the FFmpeg 7.1 libraries the shared host uses for video and ATRAC audio
  prepare    tools decrypt translate ffmpeg   (everything before compile)
  compile    compile and link build/native/bin/PSPNative.exe (profile "generic": the shared PSP host, no
             game-specific code)
  play       run the game
"""
import argparse
import hashlib
import json
import io
import os
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = REPO / '.local/pspport'
FW = WORK / 'fw'
LOAD_BASE = '0x08804000'   # where the PSP kernel loads a user-mode PRX (EBOOT); fixed-address ELFs keep their own
UNIT_SPAN = '0x8000'

PSPDECRYPT_SHA256 = '0d01400abf40260a12c41cfb201ca0d326767f5b5c9374c5fbeb0504fd6a6db2'
PSPDECRYPT_COMMIT = 'c156627db7634d395c380c0a9589130f603307fc'
PSPDECRYPT_URL = f'https://codeload.github.com/John-K/pspdecrypt/zip/{PSPDECRYPT_COMMIT}'
PRXDECRYPT_MAIN = r'''// Decrypts one PRX/EBOOT with pspdecrypt's PRX decrypter (written by tools/pspport).
#include <cstdio>
#include <vector>
extern "C" {
#include "libkirk/kirk_engine.h"
#include "libkirk/SHA1.h"
}
#include "PrxDecrypter.cpp"
int main(int argc, char** argv) {
  if (argc < 3) { std::fprintf(stderr, "usage: prxdecrypt in out\n"); return 2; }
  FILE* f = std::fopen(argv[1], "rb"); if (!f) return 3;
  std::fseek(f, 0, SEEK_END); long n = std::ftell(f); std::fseek(f, 0, SEEK_SET);
  std::vector<u8> in(n), out(n + 0x100000);
  std::fread(in.data(), 1, n, f); std::fclose(f);
  kirk_init();
  int r = pspDecryptPRX(in.data(), out.data(), (u32)n, nullptr, true);
  if (r <= 0) { std::fprintf(stderr, "decryption failed (%d)\n", r); return 1; }
  f = std::fopen(argv[2], "wb"); std::fwrite(out.data(), 1, r, f); std::fclose(f);
  std::printf("decrypted %d bytes\n", r);
  return 0;
}
'''


class Port:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.files = self.dir / 'game_files'
        self.build = self.dir / 'build'
        self.eboot = self.build / 'EBOOT.dec'
        self.gen = self.build / 'gen'
        self.native = self.build / 'native'
        self.exe = self.native / 'bin' / ('PSPNative.exe' if os.name == 'nt' else 'PSPNative')


def parallel_args(jobs):
    """The jobs option of a build command.

    Under the launcher's worker monitor (PORT_WORKERS_AUTO=1 and a jobserver in MAKEFLAGS; port-installer's
    setup/port_workers.py) there is none: Ninja takes its jobs from the jobserver, which the monitor moves with the
    free RAM and the CPU. Otherwise it is the number given."""
    if os.environ.get('PORT_WORKERS_AUTO') == '1' and 'jobserver-auth' in os.environ.get('MAKEFLAGS', ''):
        return []
    return ['--parallel', str(jobs)]


def env_jobs():
    """PORT_JOBS: the number of jobs the launcher's setup chose (0 when it is not set)."""
    try:
        return max(0, int(os.environ.get('PORT_JOBS', '0')))
    except ValueError:
        return 0


def log(msg):
    print(msg, flush=True)


def run(cmd, cwd=None, env=None):
    log('$ ' + ' '.join(str(c) for c in cmd))
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env)
    if r.returncode != 0:
        raise SystemExit(f'failed ({r.returncode}): {cmd[0]}')


def native_tool_path():
    if os.name == 'nt':
        return
    key = 'macos' if sys.platform == 'darwin' else 'linux'
    config = json.loads((REPO / 'launcher.json').read_text(encoding='utf-8'))
    directories = []
    for tool in config.get(key, {}).get('deps', {}).get('tools', []):
        if tool.get('check'):
            executable = REPO / tool['check']
            if executable.is_file():
                directories.append(str(executable.parent))
    if sys.platform == 'darwin':
        directories.extend(p for p in ('/opt/homebrew/bin', '/usr/local/bin') if Path(p).is_dir())
    os.environ['PATH'] = os.pathsep.join([*directories, os.environ.get('PATH', '')])


def need(name):
    path = shutil.which(name)
    if not path:
        raise SystemExit(f'{name} was not found: run this through the launcher or Setup (they put the build tools in PATH)')
    return path


def sfo_title(sfo_path):
    """TITLE of a PARAM.SFO, or None."""
    try:
        data = Path(sfo_path).read_bytes()
        magic, _, keys, values, count = struct.unpack_from('<4sIIII', data, 0)
        if magic != b'\0PSF':
            return None
        for i in range(count):
            key_off, fmt, length, _, data_off = struct.unpack_from('<HHIII', data, 20 + i * 16)
            key = data[keys + key_off:data.index(b'\0', keys + key_off)].decode('ascii', 'replace')
            if key == 'TITLE':
                return data[values + data_off:values + data_off + length].split(b'\0')[0].decode('utf-8', 'replace').strip()
    except (OSError, ValueError, struct.error):
        return None
    return None


# ------------------------------------------------------------------ steps

def step_tools(port, args):
    exes = [FW / ('psp_recomp.exe' if os.name == 'nt' else 'psp_recomp'), FW / ('psp_analyze.exe' if os.name == 'nt' else 'psp_analyze')]
    if all(e.is_file() for e in exes) and not args.force:
        log('- PSPRecomp tools: already built')
        return
    need('cmake'), need('ninja')
    run(['cmake', '-S', REPO, '-B', FW, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DPSPRECOMP_PROFILE=',
         '-DPSPRECOMP_BUILD_TESTS=OFF'])
    run(['cmake', '--build', FW, '--target', 'psp_recomp', 'psp_analyze'])


def prxdecrypt():
    exe = WORK / 'pspdecrypt' / ('prxdecrypt.exe' if os.name == 'nt' else 'prxdecrypt')
    if exe.is_file():
        return exe
    src = WORK / 'pspdecrypt' / f'pspdecrypt-{PSPDECRYPT_COMMIT}'
    if not (src / 'PrxDecrypter.cpp').is_file():
        log(f'Downloading pspdecrypt {PSPDECRYPT_COMMIT[:10]} (John-K, GPL-3.0; compiled and kept on this PC only)')
        with urllib.request.urlopen(urllib.request.Request(PSPDECRYPT_URL, headers={'User-Agent': 'pspport'}), timeout=120) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != PSPDECRYPT_SHA256:
            raise SystemExit('pspdecrypt archive SHA-256 mismatch')
        shutil.rmtree(src.parent, ignore_errors=True)
        src.parent.mkdir(parents=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            top = z.namelist()[0].split('/')[0]
            z.extractall(src.parent)
        (src.parent / top).rename(src)
    (src / 'prxdecrypt_main.cpp').write_text(PRXDECRYPT_MAIN, encoding='utf-8')
    objs = []
    for c in sorted((src / 'libkirk').glob('*.c')):
        obj = src.parent / (c.stem + '.o')
        run([need('clang'), '-c', '-O2', '-w', '-o', obj, c], cwd=src)
        objs.append(obj)
    run([need('clang++'), '-O2', '-std=c++17', '-w', *(['-static'] if os.name == 'nt' else []), '-o', exe, 'prxdecrypt_main.cpp', *objs], cwd=src)
    return exe


def step_decrypt(port, args):
    if port.eboot.is_file() and not args.force:
        log('- decrypted EBOOT: already done')
        return
    source = port.files / 'PSP_GAME/SYSDIR/EBOOT.BIN'
    if not source.is_file():
        raise SystemExit(f'{source} is missing: install the game files first (the launcher does it from your disc)')
    port.build.mkdir(parents=True, exist_ok=True)
    head = source.read_bytes()[:4]
    if head == b'\x7fELF':
        log('EBOOT.BIN is a plain ELF: copied')
        shutil.copyfile(source, port.eboot)
        return
    if head != b'~PSP':
        raise SystemExit('EBOOT.BIN is neither an encrypted PSP executable (~PSP) nor an ELF')
    tmp = port.eboot.with_suffix('.part')
    run([prxdecrypt(), source, tmp])
    if tmp.read_bytes()[:4] != b'\x7fELF':
        raise SystemExit('the decrypted EBOOT is not an ELF (compressed or an unknown encryption)')
    tmp.replace(port.eboot)


def step_translate(port, args):
    done = port.gen / 'generated_registry.cpp'
    # Code a run had to interpret (build/learned.txt, written by the runtime's fallback interpreter) is translated
    # too, as extra seeds: a translation older than that list is done again.
    learned = port.build / 'learned.txt'
    relearn = learned.is_file() and done.is_file() and learned.stat().st_mtime > done.stat().st_mtime
    profile_args, profile_signature = profile_codegen_options(port)
    input_state = port.build / 'profile_codegen_inputs.json'
    previous_signature = input_state.read_text(encoding='utf-8') if input_state.is_file() else ''
    profile_inputs_changed = previous_signature != profile_signature
    if done.is_file() and not args.force and not relearn and not profile_inputs_changed:
        log('- translated code: already done')
        return
    if learned.is_file():
        os.environ['PSPRECOMP_EXTRA_SEEDS'] = str(learned)
        log(f'- {sum(1 for _ in learned.open())} addresses a run interpreted: translated this time')
    recomp = FW / ('psp_recomp.exe' if os.name == 'nt' else 'psp_recomp')
    # Written into a temporary folder and renamed at the end, so a stopped translation is redone from scratch
    # instead of leaving half the units behind.
    tmp = port.build / 'gen.part'
    shutil.rmtree(tmp, ignore_errors=True)
    run([recomp, port.eboot, '--auto', tmp, LOAD_BASE, UNIT_SPAN, *profile_args])
    replace_keeping_unchanged(tmp, port.gen)
    input_state.write_text(profile_signature, encoding='utf-8')


def replace_keeping_unchanged(new, old):
    """Moves the translation in `new` to `old`. A unit whose text did not change keeps its file and date, so a
    retranslation after a patch is switched on or off recompiles only the units the patch touches."""
    if not old.is_dir():
        new.rename(old)
        return
    fresh = {f.relative_to(new) for f in new.rglob('*') if f.is_file()}
    for f in [f for f in old.rglob('*') if f.is_file()]:
        if f.relative_to(old) not in fresh:
            f.unlink()
    for rel in fresh:
        src, dst = new / rel, old / rel
        if dst.is_file() and dst.stat().st_size == src.stat().st_size and dst.read_bytes() == src.read_bytes():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.replace(dst)
    shutil.rmtree(new, ignore_errors=True)


def profile_codegen_options(port):
    """Return optional profile lists and a content signature used to invalidate translation."""
    patches = port.dir / 'patches.toml'
    hooks = port.dir / 'hooks.toml'
    lists = [path for path in (patches, hooks) if path.is_file()]
    if not lists:
        return [], '{}'

    settings = None
    settings_candidates = sorted((port.native / 'bin').glob('*Native.ini'))
    if not settings_candidates:
        settings_candidates = sorted((port.dir / 'config').glob('*Native.ini'))
    if not settings_candidates:
        # Before the first compile the game's ini is not there yet: the generic profile's default is what it starts from.
        default = REPO / 'profiles' / 'generic' / 'config' / 'HostNative.ini'
        settings_candidates = [default] if default.is_file() else []
    if len(settings_candidates) > 1:
        raise SystemExit(f'Choose one profile settings file for codegen under {settings_candidates[0].parent}')
    if settings_candidates:
        settings = settings_candidates[0]

    options = []
    if patches.is_file():
        options.extend(['--patches', str(patches)])
        if settings is not None:
            options.extend(['--settings', str(settings)])
    if hooks.is_file():
        options.extend(['--hooks', str(hooks)])
    inputs = {
        (str(path.relative_to(port.dir)) if path.is_relative_to(port.dir) else str(path)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in lists
    }
    # The settings only matter through the patches they switch on: a change of resolution or volume must not
    # retranslate the game. When a condition cannot be read here, the whole settings file counts (as psp_recomp
    # will report the error itself).
    if patches.is_file() and settings is not None:
        try:
            inputs['enabled_patches'] = enabled_patches(patches, settings)
        except ValueError:
            inputs['settings'] = hashlib.sha256(settings.read_bytes()).hexdigest()
    return options, json.dumps(inputs, sort_keys=True, separators=(',', ':'))


def read_ini_settings(path):
    """Section.Key -> value, read as psp_recomp reads the settings (';' and '#' start a comment)."""
    settings, section = {}, ''
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = line.split(';', 1)[0].split('#', 1)[0].strip()
        if not line:
            continue
        if line.startswith('[') and line.endswith(']'):
            section = line[1:-1].strip()
        elif '=' in line and section:
            key, value = line.split('=', 1)
            settings.setdefault(section + '.' + key.strip(), value.strip())
    return settings


def setting_condition(condition, settings):
    """Same rule as setting_condition() in tools/codegen_main.cpp; ValueError when it cannot be decided."""
    if condition == 'always':
        return True
    op = next((o for o in ('>=', '<=', '==', '!=', '>', '<') if o in condition), '=' if '=' in condition else '')
    name = (condition.split(op, 1)[0] if op else condition).strip()
    if '.' not in name or name not in settings:
        raise ValueError(condition)
    actual = settings[name].strip()

    def number(text):
        try:
            return float(text)
        except ValueError:
            return None
    if not op:
        low = actual.lower()
        if low in ('true', 'yes', 'on', 'enabled'):
            return True
        if low in ('false', 'no', 'off', 'disabled'):
            return False
        if number(actual) is None:
            raise ValueError(condition)
        return number(actual) != 0.0
    expected = condition.split(op, 1)[1].strip()
    a, e = number(actual), number(expected)
    if op in ('=', '=='):
        return a == e if a is not None and e is not None else actual == expected
    if op == '!=':
        return a != e if a is not None and e is not None else actual != expected
    if a is None or e is None:
        raise ValueError(condition)
    return {'>': a > e, '<': a < e, '>=': a >= e, '<=': a <= e}[op]


def enabled_patches(patches, settings):
    """The addresses of the patches.toml entries the settings switch on, in file order."""
    values = read_ini_settings(settings)
    on, address = [], None
    for line in patches.read_text(encoding='utf-8').splitlines():
        line = line.split('#', 1)[0].strip()
        if line.startswith('[['):
            address = None
        elif line.startswith('address') and '=' in line:
            address = line.split('=', 1)[1].strip()
        elif line.startswith('enabled_by') and '=' in line:
            if setting_condition(line.split('=', 1)[1].strip().strip('"'), values):
                on.append(address)
    return on


def step_ffmpeg(port, args):
    if os.name != 'nt':
        run([need('pkg-config'), '--exists', 'libavcodec', 'libavformat', 'libavutil',
             'libswresample', 'libswscale', 'sdl2'])
        return
    if (REPO / 'host/third_party/ffmpeg/lib/avcodec.lib').is_file() and not args.force:
        log('- FFmpeg: already downloaded')
        return
    run([sys.executable, REPO / 'tools/pspport/fetch_ffmpeg.py'])


def step_prepare(port, args):
    for step in (step_tools, step_decrypt, step_translate, step_ffmpeg):
        step(port, args)


def step_compile(port, args):
    need('cmake'), need('ninja')
    title = sfo_title(port.files / 'PSP_GAME/PARAM.SFO') or port.dir.name
    title = ''.join(c for c in title if c not in '"\\;$') or 'PSPRecomp'
    gen = str(port.gen).replace('\\', '/')
    run(['cmake', '-S', REPO, '-B', port.native, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', '-DPSPRECOMP_PROFILE=generic',
         f'-DGENERIC_GENERATED_DIR={gen}', f'-DGENERIC_TITLE={title}', '-DPSPRECOMP_BUILD_TESTS=OFF'])
    run(['cmake', '--build', port.native, '--target', 'PSPNative', *parallel_args(args.jobs)])


def step_play(port, args):
    if not port.exe.is_file():
        raise SystemExit('The game is not built yet: install it from the launcher.')
    # Patches are applied when the game is translated: one switched on or off in the launcher (patches.toml in the
    # port folder, or a setting a patch depends on, such as the frame rate) is translated and compiled in before
    # playing. Only the units the patch touches are recompiled.
    state = port.build / 'profile_codegen_inputs.json'
    _, signature = profile_codegen_options(port)
    if (state.read_text(encoding='utf-8') if state.is_file() else '{}') != signature:
        log('- patches or the settings they depend on changed: translating and compiling them in')
        step_translate(port, args)
        step_compile(port, args)
    # Untranslated code runs interpreted; the addresses go to build/learned.txt for the next translation.
    # input.ini in the port folder: this game's controller settings (port_input), over the global ones.
    env = {**os.environ, 'PSPRECOMP_LEARN_FILE': str(port.build / 'learned.txt'), 'PORT_INPUT_GAME_DIR': str(port.dir)}
    if os.name != 'nt':
        r = subprocess.run([str(port.exe), str(port.eboot), str(port.files)], cwd=port.exe.parent, env=env)
        raise SystemExit(r.returncode)
    # [Rendering] GraphicsApi=Vulkan: Direct3D 12 on Vulkan through vkd3d-proton and DXVK (vulkan_layer.py).
    import configparser
    sys.path.insert(0, str(Path(__file__).resolve().parent))   # vulkan_layer.py, next to this script
    import vulkan_layer
    ini = configparser.ConfigParser(strict=False, inline_comment_prefixes=(';', '#'), interpolation=None)
    try:
        ini.read(port.exe.parent / 'PSPNative.ini', encoding='utf-8')
    except configparser.Error:
        pass
    api = ini.get('Rendering', 'GraphicsApi', fallback='Native').strip().lower()
    cache = Path(__file__).resolve().parents[2] / '.local/downloads/vulkan'
    vulkan_layer.stage(port.exe.parent, 'd3d12', api == 'vulkan', cache)
    # [Display] UpscaleFilter=DLSS: NVIDIA's network next to the game (port_dlss).
    vulkan_layer.stage_dlss(port.exe.parent, ini.get('Display', 'UpscaleFilter', fallback='').strip().lower() == 'dlss', cache)
    r = subprocess.run([str(port.exe), str(port.eboot), str(port.files)], cwd=port.exe.parent, env=env)
    sys.exit(r.returncode)


STEPS = {'tools': step_tools, 'decrypt': step_decrypt, 'translate': step_translate, 'ffmpeg': step_ffmpeg,
         'prepare': step_prepare, 'compile': step_compile, 'play': step_play,
         'all': lambda p, a: (step_prepare(p, a), step_compile(p, a))}


def main():
    native_tool_path()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=STEPS)
    ap.add_argument('--port', default='.')
    ap.add_argument('--jobs', type=int, default=env_jobs() or max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args()
    STEPS[args.step](Port(args.port), args)


if __name__ == '__main__':
    main()
