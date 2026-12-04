#!/usr/bin/env python3
"""settings_check: checks that the PC settings the launcher writes reach the running game.

usage: python tools/pspport/settings_check.py --port DIR [--seconds N] [--only NAME ...]

For each case it writes one or more keys into the port's build/native/bin/PSPNative.ini (the file the launcher edits),
starts the built game for a few seconds, stops it and looks for the line the host prints when it applies that setting.
The ini is restored afterwards. A case passes when every expected text is in the game's output. The game must be built
(pspport compile); patches.toml is not translated again here (the frame rate case only checks the pacing target).
"""
import argparse
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vulkan_layer  # noqa: E402  (next to this script)

# name: (writes {(section, key): value}, texts the output must hold)
CASES = {
    'filter-nearest': ({('Display', 'UpscaleFilter'): 'Nearest'}, ['/ Nearest /']),
    'filter-bilinear': ({('Display', 'UpscaleFilter'): 'Bilinear'}, ['/ Bilinear /']),
    'filter-fsr': ({('Display', 'UpscaleFilter'): 'FSR'}, ['/ FSR 1.0 /']),
    'filter-dlss': ({('Display', 'UpscaleFilter'): 'DLSS', ('Rendering', 'InternalResolutionMode'): 'Scale',
                     ('Rendering', 'InternalScale'): '2'}, ['/ DLSS /', 'DLSS ready']),
    'aspect-preserve': ({('Display', 'AspectRatio'): 'Preserve'}, [re.compile(r'Display output:\s+\S+ / Preserve')]),
    'aspect-stretch': ({('Display', 'AspectRatio'): 'Stretch'}, [re.compile(r'Display output:\s+\S+ / Stretch')]),
    'window': ({('Display', 'Fullscreen'): 'false'}, [re.compile(r'Display output:.* / windowed')]),
    'fullscreen': ({('Display', 'Fullscreen'): 'true'}, [re.compile(r'Display output:.* / fullscreen')]),
    'vsync-on': ({('Display', 'VSync'): 'true'}, [re.compile(r'Display output:.* / vsync')]),
    'vsync-off': ({('Display', 'VSync'): 'false'}, [re.compile(r'Display output:.* / no vsync')]),
    'msaa-1': ({('Rendering', 'MSAA'): '1'}, ['actual MSAA 1x']),
    'msaa-4': ({('Rendering', 'MSAA'): '4'}, ['actual MSAA 4x']),
    'resolution-psp': ({('Rendering', 'InternalResolutionMode'): 'PSP'},
                       ['Internal resolution:  480x272', 'physical target: 480x272']),
    'resolution-scale-3': ({('Rendering', 'InternalResolutionMode'): 'Scale', ('Rendering', 'InternalScale'): '3'},
                           ['Internal resolution:  1440x816', 'physical target: 1440x816']),
    'framerate-30': ({('Timing', 'FrameRate'): '30'}, ['[frame-rate] target=30']),
    'framerate-60': ({('Timing', 'FrameRate'): '60'}, ['[frame-rate] target=60']),
}


def set_keys(text, writes):
    """The ini text with each (section, key) set; a key that is missing is added at the end of its section."""
    lines = text.splitlines()
    for (section, key), value in writes.items():
        start = next((i for i, l in enumerate(lines) if l.strip().lower() == f'[{section.lower()}]'), None)
        if start is None:
            lines += ['', f'[{section}]', f'{key}={value}']
            continue
        end = next((i for i in range(start + 1, len(lines)) if lines[i].strip().startswith('[')), len(lines))
        for i in range(start + 1, end):
            if re.match(rf'\s*{re.escape(key)}\s*=', lines[i], re.I):
                lines[i] = f'{key}={value}'
                break
        else:
            lines.insert(end, f'{key}={value}')
    return '\n'.join(lines) + '\n'


def run_case(exe, eboot, files, seconds):
    """The game's console output and the lines it adds to PSPNative.log (DLSS, FSR and GPU messages go there)."""
    out = exe.parent / 'settings_check.log'
    runtime_log = exe.parent / 'PSPNative.log'   # written again from the start by every run
    runtime_log.unlink(missing_ok=True)
    with out.open('wb') as log:
        p = subprocess.Popen([str(exe), str(eboot), str(files)], cwd=exe.parent, stdout=log, stderr=subprocess.STDOUT)
        try:
            p.wait(seconds)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    text = out.read_text(encoding='utf-8', errors='replace')
    out.unlink()
    if runtime_log.is_file():
        text += chr(10) + runtime_log.read_text(encoding='utf-8', errors='replace')
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', required=True)
    ap.add_argument('--seconds', type=float, default=12)
    ap.add_argument('--only', nargs='*', default=None)
    args = ap.parse_args()
    port = Path(args.port).resolve()
    bin_dir = port / 'build/native/bin'
    exe = bin_dir / ('PSPNative.exe' if os.name == 'nt' else 'PSPNative')
    ini = bin_dir / 'PSPNative.ini'
    if not exe.is_file() or not ini.is_file():
        raise SystemExit('build the game first (pspport compile)')
    original = ini.read_bytes()
    failed = 0
    try:
        for name, (writes, expect) in CASES.items():
            if args.only and name not in args.only:
                continue
            # The runtime log is written line by line, so the lines are there when the game is stopped.
            log_keys = {('Diagnostics', 'LogToFile'): 'true', ('Diagnostics', 'FlushEveryLine'): 'true'}
            ini.write_text(set_keys(original.decode('utf-8', errors='replace'), {**log_keys, **writes}), encoding='utf-8')
            # As pspport play does: NVIDIA's DLSS library next to the game when the DLSS scaler is chosen.
            vulkan_layer.stage_dlss(bin_dir, writes.get(('Display', 'UpscaleFilter')) == 'DLSS',
                                    Path(__file__).resolve().parents[2] / '.local/downloads/vulkan')
            text = run_case(exe, port / 'build/EBOOT.dec', port / 'game_files', args.seconds)
            missing = [e if isinstance(e, str) else e.pattern for e in expect
                       if not (e in text if isinstance(e, str) else e.search(text))]
            shown = [l for l in text.splitlines() if l.startswith(('Display output', 'Internal resolution', 'DX12 physical',
                                                                  '[frame-rate]')) or 'DLSS' in l or 'FSR' in l]
            print(f'{"ok  " if not missing else "FAIL"} {name}' + ('' if not missing else f'  missing: {missing}'))
            for l in shown[:4]:
                print('       ' + l)
            failed += bool(missing)
            time.sleep(1)
    finally:
        ini.write_bytes(original)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
