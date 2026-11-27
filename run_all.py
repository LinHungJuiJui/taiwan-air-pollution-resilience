# -*- coding: utf-8 -*-
"""run_all.py — 依序執行 code_v2 全部模組。用法：python run_all.py"""
import importlib

MODULES = ['i01_indicators', 'i02_weights', 'f01_fig_indicators', 'f02_fig_resilience', 'f03_fig_equity']

if __name__ == '__main__':
    for m in MODULES:
        print(f'\n========== {m} ==========')
        importlib.import_module(m).main()
