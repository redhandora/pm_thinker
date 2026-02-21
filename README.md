# Polymarket Arbitrage Bot

币安信号驱动的 Polymarket 套利系统。监听 BTC 价格放量突破信号，在 Polymarket 5 分钟预测市场中执行自动化交易。

## 系统设计

### 数据流

```
Binance WebSocket ──→ Signal Detector ──→ Market Scanner ──→ Trader ──→ Position Manager
     (实时交易流)        (放量突破检测)      (5min市场发现)    (下单执行)    (止损/止盈)
                              │                                  │
                         Metrics/Logger                    Risk Controls
```

### 核心模块

| 模块 | 文件 | 职责 |
|------|------|------|
| WebSocket 客户端 | `src/binance/websocket_client.py` | 维持币安持久连接，自动重连（5次/30s超时） |
| 信号检测器 | `src/binance/signal_detector.py` | 双缓冲区算法：60s 基线 + 5s 触发窗口 |
| 市场扫描器 | `src/polymarket/market_scanner.py` | 每30s扫描 Gamma API，筛选 BTC 5min 市场 |
| 交易执行器 | `src/polymarket/trader.py` | 基于 py-clob-client 的 GTC 订单管理 |
| 仓位管理器 | `src/polymarket/position_manager.py` | 止盈(0.88卖50%)、止损(BTC回调50%全平) |
| 配置管理 | `src/core/config.py` | 三层配置：环境变量 → YAML → 默认值 |
| 日志系统 | `src/core/logger.py` | 分类日志：trades/signals/errors/performance |
| 指标追踪 | `src/core/metrics.py` | 实时指标：延迟、价格、PnL、成功率 |

### 信号检测算法

```
baseline_vol_per_sec = sum(60s历史成交量) / 时间跨度
recent_vol_per_sec   = sum(5s最近成交量) / 时间跨度
volume_ratio         = recent / baseline

触发条件: volume_ratio > 2.0 AND price_change > 0.3%
冷却期: 10秒内不重复触发
方向: last_price > first_price → BULLISH, 否则 BEARISH
```

### 交易策略

- **入场**: Polymarket YES token 价格 < 0.75 时买入
- **止盈**: 价格 ≥ 0.88 时卖出 50%
- **止损**: BTC 价格从信号价回调超过 50% 时全部平仓
- **风控**: 最大持仓 3 个，每日亏损上限 50 USDC

## 快速开始

```bash
# 安装
pip install -r requirements.txt
cp config/.env.example .env  # 编辑填入 POLYGON_RPC_URL 和 PRIVATE_KEY

# 测试模式（不执行真实交易）
python src/main.py --dry-run

# 生产模式
python src/main.py
```

## 配置

业务参数在 `config/config.yaml`，敏感信息在 `.env`。

```yaml
signal:
  volume_threshold: 2.0      # 成交量倍数阈值
  price_threshold: 0.003     # 价格波动阈值 (0.3%)
  lookback_seconds: 60       # 基线窗口
  trigger_window: 5          # 触发窗口（秒）

trading:
  trade_amount: 10           # 每次交易金额（USDC）

risk:
  max_positions: 3           # 最大同时持仓数
  daily_loss_limit: 50       # 每日最大亏损（USDC）
```

## 测试

```bash
pytest tests/ -v                                    # 全部测试
pytest tests/test_signal_detector.py -v             # 信号检测器
pytest tests/test_signal_detector.py::test_xxx -v   # 单个测试
```

## 日志

```
logs/
├── trades.log          # 交易记录
├── signals.log         # 信号触发
├── errors.log          # 错误
└── performance.log     # 性能指标
```

## 开发计划

### Phase 1: 基础设施 ✅
- [x] 项目结构搭建
- [x] 币安 WebSocket 客户端
- [x] 信号检测器
- [x] 配置管理和日志系统

### Phase 2: Polymarket 集成 ✅
- [x] 集成 py-clob-client
- [x] 市场扫描器
- [x] 交易执行逻辑

### Phase 3: 风控与测试 🔧（修复中）
- [x] 仓位管理系统
- [x] 止损止盈逻辑（有 bug，见下方问题追踪）
- [x] 单元测试
- [ ] 每日亏损限制执行
- [ ] 集成测试

### Phase 4: 优化与部署
- [x] 实时监控 UI
- [ ] 性能优化
- [ ] 生产环境部署

### 未来路线图
- [ ] 回测系统
- [ ] 多市场支持（ETH, SOL）
- [ ] 机器学习信号优化
- [ ] Telegram 通知
- [ ] Web 监控面板

---

## 已知问题追踪

> 以下问题在 code review 中发现。按优先级排列，修复后记录对应 commit ID。

### P0 — 致命问题（系统无法正常工作）

| # | 问题 | 文件 | 影响 | 状态 | Commit |
|---|------|------|------|------|--------|
| 1 | 止损公式偏差 100 倍：`signal_price * (1 - ratio/100)` 导致 0.5% 就触发，而非 50% | `position_manager.py:64` | 风控完全失效 | ✅ 已修复 | `5042daa` |
| 2 | sync/async 不匹配：`ClobClient` 是同步 API，但所有方法用 `await` 调用，运行时 TypeError | `trader.py` | 交易功能无法运行 | ✅ 已修复 | `8ee9d62` |
| 3 | 每日亏损限制未实现：`daily_loss_limit` 只在 config 中定义，代码中无任何检查或执行逻辑 | `main.py`, `position_manager.py` | 风控缺失 | ✅ 已修复 | `d1b7065` |

### P1 — 严重问题（会导致崩溃或资源泄漏）

| # | 问题 | 文件 | 影响 | 状态 | Commit |
|---|------|------|------|------|--------|
| 4 | `display_task` 关闭时未取消，`finally` 块只取消了 `market_scan_task` | `main.py:290-295` | 进程无法正常退出 | ✅ 已修复 | `97fd8ee` |
| 5 | 时区处理 bug：`datetime.now(end_time.tzinfo)` 当 tzinfo=None 时抛 TypeError | `market_scanner.py:88` | 市场扫描崩溃 | ✅ 已修复 | `97fd8ee` |
| 6 | 所有 API 调用无超时保护，无订单状态确认轮询 | `trader.py` | API 挂起导致整个 bot 冻结 | ✅ 已修复 | `8ee9d62` |

### P2 — 中等问题（影响准确性或性能）

| # | 问题 | 文件 | 影响 | 状态 | Commit |
|---|------|------|------|------|--------|
| 7 | 时间源不一致：trade_history 用 Binance 时间戳，cooldown 用 `time.time()` | `signal_detector.py` | 信号窗口计算偏差 | ✅ 已修复 | `909a3c8` |
| 8 | YES token 假设：`tokens[0]` 不一定是 YES token | `market_scanner.py:113` | 可能买错方向 | ✅ 已修复 | `909a3c8` |
| 9 | aiohttp Session 未复用：每次 API 调用创建新 session | `market_scanner.py` | 性能浪费 | ✅ 已修复 | `909a3c8` |
| 10 | 市场时间窗口过宽：`0 < time_diff < 600` 包含即将到期的市场 | `market_scanner.py:92` | 来不及交易 | ✅ 已修复 | `909a3c8` |

### P3 — 改进项（提升质量）

| # | 问题 | 文件 | 影响 | 状态 | Commit |
|---|------|------|------|------|--------|
| 11 | 信号方向判断脆弱：仅比较首尾价格，应使用 VWAP | `signal_detector.py` | 方向判断不准 | ✅ 已修复 | `1b5baa0` |
| 12 | 缺少时间退出策略：市场到期前应强制平仓 | `position_manager.py` | 到期风险 | ✅ 已修复 | `1b5baa0` |
| 13 | PositionManager 无并发保护：多 async 上下文读写 positions 字典 | `position_manager.py` | 潜在竞态条件 | ✅ 已修复 | `1b5baa0` |

---

## 风险提示

本软件仅供教育和研究目的。使用本软件进行交易的所有风险由用户自行承担。

- 仅使用可承受损失的资金
- 从小额开始（10-50 USDC）
- 使用专用测试钱包，永远不要使用主钱包

## 许可证

MIT License
