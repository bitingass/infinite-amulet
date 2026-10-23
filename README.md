# Infinite Amulet

饥荒联机版无限护符模组。作者：Frankie Zhang。

创意工坊 ID：[`3728510148`](https://steamcommunity.com/sharedfiles/filedetails/?id=3728510148)。

## 1.0.2 修复

修复红、绿、橙护符的无限耐久实现可能生成 NaN，导致角色存档无法读取的问题。

1.0.1 将耐久上限和当前耐久都设为 `math.huge`。游戏读取耐久百分比时会计算 `inf / inf`，得到 NaN。遗迹迷宫箱子的随机耐久陷阱会把这个百分比写回耐久值，使玩家存档出现 `uses=-1.#IND` 等非法 Lua 内容。切换洞穴与地面时可能因此读取旧角色存档，看起来像地下战利品丢失。

1.0.2 保留护符原有的有限耐久上限，通过阻止 `Use()` 消耗保持无限使用，并对写入的非有限耐久值进行修正。燃料类护符的原有逻辑保持不变。

更新可防止这个原因再次破坏存档，但不能自动修复已经包含非法 Lua 内容的旧存档。旧档需要先备份，再单独修复损坏的角色快照。

## 本地测试

需要 Python、Lupa，以及本机安装的饥荒联机版。回归测试读取本机游戏的 `scripts.zip`，仓库不包含游戏原版源码或个人存档。

安装测试依赖：

```powershell
python -m pip install -r tests/requirements.txt
```

运行测试，将参数替换为游戏安装目录：

```powershell
python tests/test_amulet_fix.py --game-dir "你的饥荒联机版安装目录"
```

可用 `python tests/test_amulet_fix.py --help` 查看可选参数。

## 发布

使用本项目目录更新原有创意工坊条目 `3728510148`，避免新建重复条目。运行时文件为 `modmain.lua`、`modinfo.lua` 和 `images/`。发布前在测试存档中验证：装备护符、打开遗迹箱子、携带物品往返洞穴、保存退出并重新进入。

此版本的自动检查覆盖耐久计算和存取逻辑；仍需上述游戏内验证。
