# -*- coding: utf-8 -*-
"""卸载入口：等价于 python install_plugin.py --uninstall"""
import os, sys, runpy
here = os.path.dirname(os.path.abspath(__file__))
target = os.path.join(here, "install_plugin.py")
sys.argv = [target, "--uninstall"]
runpy.run_path(target, run_name="__main__")
