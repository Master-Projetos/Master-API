"""Suggest rows for data/neighborhood.csv from the clients (viabilidade) sheet.

The API already applies the fixed rules (standardize_neighborhood); this
script groups what is left: typos, names cut at 20 chars and spelling
variants of the same neighborhood in a city. Rows already in the CSV are
kept, so manual corrections survive a rerun. Review the report before
committing the CSV.

Usage: poetry run python -m scripts.standardize_neighborhoods
"""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from app.core.constants import VIABILIDADE_SHEET_URL
from app.modules.clients.services import (
    CITY,
    EXCLUDED_CITIES,
    NEIGHBORHOOD,
    normalize,
    standardize_neighborhood,
)

STANDARD = 'BAIRRO PADRAO'

# The sheet's source system cuts names at this length.
CUT_LENGTH = 20

# Keys shorter than this are too short to tell typos from other names.
MIN_FUZZY_LENGTH = 6
# Keys this long accept two typos instead of one.
LONG_KEY_LENGTH = 12
# Cut keys shorter than this are too vague to complete by prefix.
MIN_PREFIX_LENGTH = 8

STOPWORDS = {'DE', 'DA', 'DO', 'DOS', 'DAS', 'E', 'BAIRRO'}

GENERIC_WORDS = {
    'CONJUNTO', 'HABITACIONAL', 'RESIDENCIAL', 'CONDOMINIO', 'JARDIM',
    'VILA', 'PARQUE', 'LOTEAMENTO', 'NOSSA', 'SENHORA', 'SANTA', 'SANTO',
    'SAO', 'DISTRITO', 'INDUSTRIAL', 'CHACARA', 'COHAB',
}  # fmt: skip

# Close spellings that are different neighborhoods; never fuzzy-merged.
DISTINCT_NAMES = {
    'JARDIM ATALAIA', 'JARDIM ITALIA', 'VILA IARA', 'VILA TARA',
    'VILA NADIR', 'VILA NAIR', 'VIDA NOVA', 'VILA NOVA',
    'JARDIM SERRANO', 'JARDIM SERRADO', 'JARDIM BELA VISTA',
    'JARDIM BOA VISTA', 'JARDIM SANTA JULIA', 'JARDIM SANTA LUZIA',
    'SANTA EUGENIA', 'SANTA EFIGENIA', 'JARDIM SANDRA MARIA',
    'JARDIM SONIA MARIA', 'JARDIM SANTA MARIA', 'SITIO SAO JOSE',
    'SITIO SAO JOAO',
}  # fmt: skip


def is_cut(name):
    return len(name) >= CUT_LENGTH


def group_key(name):
    words = [
        'CHACARA' if word == 'CHACARAS' else word
        for word in standardize_neighborhood(name).split()
    ]
    # A cut name may end in the start of a word that looks like a stopword.
    last = words[-1:] if is_cut(name) else []
    words = [w for w in words[: len(words) - len(last)] if w not in STOPWORDS]
    return ' '.join(
        word.replace('Y', 'I').replace('TH', 'T').replace('Z', 'S')
        for word in words + last
    )


DISTINCT_KEYS = {group_key(name) for name in DISTINCT_NAMES}


def markers(key):
    return {
        word
        for word in key.split()
        if len(word) == 1 or any(c.isdigit() for c in word)
    }


def is_generic(key):
    return all(
        word in STOPWORDS or any(g.startswith(word) for g in GENERIC_WORDS)
        for word in key.split()
    )


def levenshtein(a, b, limit):
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (char_a != char_b),
                )
            )
        if min(current) > limit:
            return limit + 1
        previous = current
    return previous[-1]


def similar_cut(a, b):
    # The last word may be cut anywhere, so it only has to match as a prefix
    # and the typo must be in the words before it.
    *head_a, last_a = a.split()
    *head_b, last_b = b.split()
    return (
        last_a.startswith(last_b) or last_b.startswith(last_a)
    ) and levenshtein(' '.join(head_a), ' '.join(head_b), 1) <= 1


def similar(a, b, cut):
    if markers(a) != markers(b) or a in DISTINCT_KEYS or b in DISTINCT_KEYS:
        return False
    if a.replace(' ', '') == b.replace(' ', ''):
        return not (cut and (is_generic(a) or is_generic(b)))
    if min(len(a), len(b)) < MIN_FUZZY_LENGTH:
        return False
    if cut:
        return not (is_generic(a) or is_generic(b)) and similar_cut(a, b)
    limit = 2 if min(len(a), len(b)) >= LONG_KEY_LENGTH else 1
    if a.startswith(b) or b.startswith(a):
        limit = 1
    return levenshtein(a, b, limit) <= limit


def group_city(counts):
    keys = {name: group_key(name) for name in counts}
    parent = {name: name for name in counts}

    def find(name):
        while parent[name] != name:
            parent[name] = parent[parent[name]]
            name = parent[name]
        return name

    def union(a, b):
        parent[find(a)] = find(b)

    by_key = defaultdict(list)
    for name, key in keys.items():
        by_key[key].append(name)
    for names in by_key.values():
        for name in names[1:]:
            union(names[0], name)

    cut_keys = {
        key for key, names in by_key.items() if all(map(is_cut, names))
    }
    unique_keys = [key for key in by_key if key]
    for i, a in enumerate(unique_keys):
        for b in unique_keys[i + 1 :]:
            if similar(a, b, a in cut_keys or b in cut_keys):
                union(by_key[a][0], by_key[b][0])

    for name, key in keys.items():
        if not is_cut(name) or len(key) < MIN_PREFIX_LENGTH or is_generic(key):
            continue
        targets = {
            find(other)
            for other, other_key in keys.items()
            if not is_cut(other)
            and other_key != key
            and other_key.startswith(key)
            and markers(other_key) == markers(key)
        }
        if len(targets) == 1:
            union(name, targets.pop())

    groups = defaultdict(list)
    for name in counts:
        groups[find(name)].append(name)
    return list(groups.values())


def pick_standard(names, counts):
    keys = {group_key(name) for name in names}

    def score(name):
        key = group_key(name)
        complete = not any(o != key and o.startswith(key) for o in keys)
        return complete, counts[name], len(name)

    return standardize_neighborhood(max(names, key=score))


def load_counts():
    df = pd.read_csv(
        VIABILIDADE_SHEET_URL, usecols=[CITY, NEIGHBORHOOD], dtype=str
    ).dropna()
    df[CITY] = normalize(df[CITY])
    df[NEIGHBORHOOD] = normalize(df[NEIGHBORHOOD])
    df = df[~df[CITY].isin(EXCLUDED_CITIES)]

    counts = defaultdict(Counter)
    for (city, name), total in df.value_counts().items():
        counts[city][name] = total
    return counts


def load_existing(path):
    if not path.exists():
        return {}
    with path.open(encoding='utf-8') as file:
        return {
            (row[CITY], row[NEIGHBORHOOD]): row[STANDARD]
            for row in csv.DictReader(file)
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default='data/neighborhood.csv')
    parser.add_argument(
        '--report', type=Path, default='output/neighborhood_report.txt'
    )
    args = parser.parse_args()

    existing = load_existing(args.output)
    mapping = dict(existing)
    report = []

    for city, counts in sorted(load_counts().items()):
        for names in group_city(counts):
            standard = pick_standard(names, counts)
            standard = existing.get((city, standard), standard)

            for name in names:
                source = standardize_neighborhood(name)
                if source != standard:
                    mapping.setdefault((city, source), standard)

            if len(names) > 1:
                members = sorted(names, key=lambda n: -counts[n])
                report.append((city, standard, members, counts))

    with args.output.open('w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([CITY, NEIGHBORHOOD, STANDARD])
        for (city, source), standard in sorted(mapping.items()):
            writer.writerow([city, source, standard])

    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open('w', encoding='utf-8') as file:
        for city, standard, members, counts in report:
            file.write(f'{city} -> {standard}\n')
            for name in members:
                file.write(f'    {counts[name]:>6}  {name}\n')

    added = len(mapping) - len(existing)
    print(f'{len(mapping)} rows ({added} new) -> {args.output}')
    print(f'{len(report)} groups to review -> {args.report}')


if __name__ == '__main__':
    main()
