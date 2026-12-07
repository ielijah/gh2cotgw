"""Resolve the selected data-track builder and its output directory."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_edition():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edition', choices=('classic', 'boosty'), default='classic')
    return parser.parse_args().edition


def output_dir(edition):
    return ROOT / 'boosty' / 'build' if edition == 'boosty' else ROOT / 'build'


def modules(edition):
    if edition == 'classic':
        import classic_disc
        return classic_disc, None
    directory = ROOT / 'boosty'
    for module in ('harem_cards', 'harem_options', 'ordo_movie'):
        if not (directory / (module + '.py')).is_file():
            raise SystemExit(f'Missing local edition files in {directory}')
    sys.path.insert(0, str(ROOT))
    from boosty import harem_cards, harem_options
    return harem_cards, harem_options
