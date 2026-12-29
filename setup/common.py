# Shared by the setup steps
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def stop(text):
    print(f'\nSTOPPED: {text}')
    sys.exit(1)


def title(text):
    print(f'\n=== {text} ===', flush=True)


def ask(text):
    try: return input(text).strip()
    except EOFError: stop('no answer')


def running(prefix):
    """Names of the running programs that begin with this."""
    out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace').stdout
    names = {line.split('","')[0].strip('"') for line in out.splitlines() if line.startswith('"')}
    return sorted(n for n in names if n.lower().startswith(prefix.lower()))
