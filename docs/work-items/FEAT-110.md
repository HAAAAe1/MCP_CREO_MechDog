# FEAT-110：扩充免回调放样内置种子库（`five_straight`、`seven_smooth`、`eight_smooth`）

**分类：已有修复但待验收**（目标版本：0.55.0）

## 目标与范围

1. 在 Creo 10.0.0.0（release 42）实机通过已就绪常驻回调生成 `five_straight`（5 截面直纹，`feature_id=93`）、`seven_smooth`（7 截面光滑，`feature_id=115`，覆盖护卫舰 7 截面球鼻艏）与 `eight_smooth`（8 截面光滑，`feature_id=126`）三枚新放样种子，写入 `seed_library/seeds/` 与 `seed_library/validation/`。
2. 同步更新 `seed_library/seed_manifest.json` 与 `docs/seed_manifest.json`（内置种子总数由 9 枚扩充至 12 枚：直纹 2/3/4/5/6、光滑 2/3/4/5/6/7/8），并同步更新 `seeds.py` 与 `server.py` 能力说明。

## 实测与验证证据（2026-12-02）

- **分支与环境**：`codex/feat-106-frigate-mcp-improvements`，Windows + Python 3.12 + Creo 10.0.0.0（release 42）。
- **Creo 10 实机生成与免回调重绑验收**（`tools/generate_seeds_feat110.py`）：
  - `five_straight`（5/straight）：重绑体积 `68612.38 mm³`，`saved_file_reloaded_and_verified=True`。
  - `seven_smooth`（7/smooth）：重绑体积 `103375.85 mm³`，`saved_file_reloaded_and_verified=True`。
  - `eight_smooth`（8/smooth）：重绑体积 `119929.09 mm³`，`saved_file_reloaded_and_verified=True`。
- **未测范围**：Creo 9 / 12.4 实机与 WorkBuddy 黑盒验收待排期。
