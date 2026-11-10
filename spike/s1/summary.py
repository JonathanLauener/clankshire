#!/usr/bin/env python3
"""Prints the key numbers of every results/*.json file of the S1 spike (input for plan/facts/S1.md)."""
import json
import os

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')


def load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def main():
    r = load('q1_clip.json')
    if r:
        print('Q1', r['t'], [(x['N'], x['zoom'], x['diff_total'], x['ring_leak_total'], x['cells']) for x in r['runs']])
    r = load('q2_crisp.json')
    if r:
        for N in (2, 3):
            s, m = r.get(f'static_N{N}'), r.get(f'moving_N{N}')
            if s:
                print(f"Q2 N={N} img1x {s['img1x']['diff']}/{s['img1x']['total']} imgN {s['imgN']['diff']} svg2 {s['svg2']['diff']} svg3 {s['svg3']['diff']} "
                      f"moving shots {m['shots']} max diff {m['max_diff']} distinct x {m['distinct_x']}")
    for name in ('q3_scale.json', 'q3_scale_norender.json'):
        r = load(name)
        if r:
            print('Q3', name, [(x['label'], x['zoom'], x['hypr'] and x['hypr']['scale'], x['shotRatio'], x['size_events']) for x in r['runs']])
    r = load('q4_cost.json')
    if r:
        for c in r['cases']:
            print(f"Q4 {c['label']:34} cpu {c['cpu_pct']:5}% draws/s {c['draws_per_s']:5} frame {c['frame_ms_avg']:6}ms render {c.get('render_ms_avg')}ms "
                  f"scripts/s {c['scripts_per_s']} rss {c['rss_mb']} gpu {c['gpu_mb']} active {c['active']} visible {c['visible']}")
    r = load('q6_walk.json')
    if r:
        for c in r['cases']:
            print(f"Q6 {c['name']:22} screen_x {c['n_screen_x']} back {c['backward_steps']} stalls {c['stalls_mid_walk']}/{c['moving_pairs']} "
                  f"final {c['final_world_art_x']} on_tile {c['final_on_tile_centre']} map_diff_max {c['map_diff_max']} ({c['map_checked']}) "
                  f"lateness {c['timer_lateness_ms']}")
    r = load('q7_ysort.json')
    if r:
        for x in r['runs']:
            print('Q7 noid', x['noid'], 'shots', x['shots'], 'renders', x['renders'])
        for k, a in (r.get('analysis') or {}).items():
            if k != 'note':
                print('Q7', k, {m: {'lanes': len(v['lanes_x']), 'mid_reversals': v['mid_reversals'], 'too_big_steps': v['too_big_steps']} for m, v in a.items()})
    r = load('s4_tags.json')
    if r:
        print('S4 expected', r['expected_offset'], [(x['mode'], x['pairs'], x['distinct_positions'], x['offsets'][:5]) for x in r['runs']])
    r = load('q8_bigmap.json')
    if r:
        for x in r['runs']:
            b = x['pan_bench']
            print(f"Q8 {x['kind']} paint {x['first_paint_s']}s mem {x['mem_before']} -> {x['mem_loaded']} -> {x['mem_after_pan']} "
                  f"pan draws {b['draws_per_s']} frame {b['frame_ms_avg']} cpu {b['cpu_pct']} stalls {x['pan_stalls']}/{x['pan_found']} diff {x['pan_diff_max']}")
    r = load('q9_freeze.json')
    if r:
        print('Q9 portal', r['reduced_motion_portal'])
        for s in r['states']:
            print('Q9', s['state'], 'active', s['active'], 'visible', s['visible'], 'draws', s['bench']['draws_per_s'], 'ticks', s['timer_ticks_during'],
                  {k: v['distinct'] for k, v in s['elements'].items()})
    r = load('q10_gen.json')
    if r:
        for s in r['steps']:
            print('Q10', s['cmd'], s['after_s'], s['colours'])
        print('Q10 gen4 reload', r['gen4_reloaded_mod'])
    r = load('q11_font.json')
    if r:
        for fam in sorted(set(x['family'] for x in r['rows'])):
            p = {x['size']: x['colours'] for x in r['rows'] if x['family'] == fam and x['mode'] == 'plate'}
            print('Q11', fam, sorted(p.items(), key=lambda kv: kv[1])[:5])
    for name in ('q14_reload.json', 'q14_reload_norender.json'):
        r = load(name)
        if r:
            print('Q14', name, json.dumps({k: v for k, v in r.items() if k != 't'}))
    r = load('check_renderlab.json')
    if r:
        print('renderlab', r['summary'])


if __name__ == '__main__':
    main()
