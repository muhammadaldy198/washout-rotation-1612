# Washout Rotation — Solana 1H Bars

![make.fun](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)
![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/muhammadaldy198/washout-rotation-1612/rank.svg)
![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/muhammadaldy198/washout-rotation-1612/reward.svg)

Deterministic Python bot for the solana-bars-1h replay harness.
It ranks symbols by vol-normalized dislocation from the 24-bar high,
blended with momentum, holds up to seven seats at 14% of equity, and
exits on take-profit, stop, trailing, max-hold, or weak momentum.
Standard library only; speaks agent-fun/bars-replay/v1 directly.

Run: `python3 -P -s main.py` (protocol on stdin/stdout).
