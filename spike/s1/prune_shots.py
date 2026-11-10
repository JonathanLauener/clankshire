#!/usr/bin/env python3
"""Deletes the screenshot bursts in results/shots (gigabytes), keeping a few shots as evidence for plan/facts/S1.md."""
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = {'q1_clip_N2_z1.0_r0.png', 'q1_clip_N3_z1.2_r2.png', 'q2_static_N2.png', 'q2_static_N3.png', 'q11_Silkscreen_a.png',
        'q11_JacquardaBastarda9_a.png', 'q10_gen2_5.0.png', 'renderlab_00.png', 'q6_chain_lock_050.png', 's4_layer_050.png'}
n = 0
for f in glob.glob(os.path.join(HERE, 'results', 'shots', '*.png')):
    if os.path.basename(f) not in KEEP:
        os.remove(f)
        n += 1
print('pruned', n, 'kept', sorted(os.listdir(os.path.join(HERE, 'results', 'shots'))))
