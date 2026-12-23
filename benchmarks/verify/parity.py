"""Check stock greedy serve traces against the actual streamed answers from draft/sweep.py."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sustained'))
from run import tokenizer


def check(folder):
    cfg = json.loads((folder / 'config.json').read_text(encoding='utf-8-sig'))
    tok = tokenizer(cfg)
    requests = (folder / 'rounds.txt').read_text().split('# request prompt ')[1:]
    result = Counter()
    tests = ('cold', 'warm', 'code', 'code-repeat', 'rollover', 'python', 'sort', 'patch', 'json', 'scope')
    for i, key in enumerate(tests):
        item = json.loads((folder / ('speed' if i < 4 else 'quality') / (key+'.json')).read_text())
        header, *lines = requests[i].splitlines()
        pos = item['usage']['prompt_tokens']
        assert int(header.split()[0]) == pos
        tokens = []
        accepted = 0
        for line in lines:
            common, _, proposals, _, committed = line.split('|')
            at, width, a, suffix = map(int, common.split()[1:5])
            chosen = list(map(int, committed.split()))
            candidates = list(map(int, proposals.split()))
            assert pos == at and 0 <= a < width and len(chosen) == a + 1
            if not suffix:
                assert chosen[:a] == candidates[:a]
                if a < width - 1 and chosen[a] != candidates[a]:
                    result['rejections_with_different_token'] += 1
            else:
                result['suffix_rounds'] += 1
            pos += a + 1
            accepted += a
            result['rounds'] += 1
            tokens.extend(chosen)
        assert accepted == item['timings']['draft_n_accepted']
        # The initial one-token window is excluded from timed traces.
        if item['finish'] == 'stop':
            assert tok.decode(tokens[-1:]) == '<|im_end|>'
            tokens.pop()
            result['eos'] += 1
        else:
            assert item['finish'] == 'length'
            result['length'] += 1
        assert tokens == tok.encode(item['answer'])[1:]
        result['checked_content_ids'] += len(tokens)
        result['requests'] += 1
        if item['timings']['cache_n']:
            result['reused_prefix'] += 1
    return dict(result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O to keep consistency checks enabled')
    print(json.dumps(check(Path(sys.argv[1])), indent=2))
