import os
import sys

# The synthetic and greedy tests reuse the builders and toy engines of the contract tests.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "contract"))
