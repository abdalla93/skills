# Changelog

## 2.4.1 — 2026-09-10

- Documented the retry delay formula; no behavior change.

## 2.0.0 — 2025-04-02

- Replaced the v1 fixed 5-second delay with exponential backoff (base 250 ms, cap 30 s) plus additive jitter up to 20%.
