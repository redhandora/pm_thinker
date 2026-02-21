# 使用指南

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
cd /home/handora/Project/polygamer/polymarket-thinker2

# 运行设置脚本
./setup.sh
```

### 2. 配置

#### 2.1 获取 RPC 节点

**推荐：Alchemy（免费层足够测试）**

1. 访问 https://www.alchemy.com/
2. 注册账号
3. 创建新应用，选择 Polygon Mainnet
4. 复制 HTTPS URL

**备选：Infura**

1. 访问 https://www.infura.io/
2. 注册并创建项目
3. 选择 Polygon 网络
4. 复制端点 URL

#### 2.2 准备测试钱包

⚠️ **重要：创建专用测试钱包**

```bash
# 使用 MetaMask 或其他钱包创建新地址
# 仅转入少量 MATIC（用于 gas）和 USDC（用于交易）
# 建议：< 10 MATIC, < 100 USDC
```

#### 2.3 配置环境变量

编辑 `.env` 文件：

```bash
POLYGON_RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/YOUR_API_KEY
PRIVATE_KEY=0x你的私钥
POLYGON_RPC_BACKUP=https://polygon-rpc.com
```

### 3. 测试运行

```bash
# 激活虚拟环境
source venv/bin/activate

# 测试模式（不执行真实交易）
python src/main.py --dry-run
```

你应该看到：

```
[INFO] Starting Polymarket Arbitrage Bot
[INFO] Running in DRY RUN mode - no real trades will be executed
[INFO] Connected to Binance WebSocket
```

### 4. 监控输出

终端会显示实时监控界面：

```
┌─────────────────────────────────────────────────┐
│ Polymarket Arbitrage Bot | Mode: DRY RUN       │
└─────────────────────────────────────────────────┘

Real-time Metrics
┌─────────────────────────┬────────────────────────┐
│ Metric                  │ Value                  │
├─────────────────────────┼────────────────────────┤
│ Binance Ws Latency      │ 45.23ms                │
│ Btc Price               │ $51234.56              │
│ Poly Price              │ 0.6234                 │
│ Signals Detected        │ 3                      │
│ Trades Executed         │ 0                      │
│ Success Rate            │ 0.0%                   │
│ Total Pnl               │ $0.00                  │
└─────────────────────────┴────────────────────────┘

Current Market
┌─────────────────────────────────────────────────┐
│ Question: Will BTC be above $51,000 at 14:35?  │
│ Price: $0.6234                                  │
│ Volume: $1234.56                                │
│ Ends: 2026-02-21T14:35:00Z                      │
└─────────────────────────────────────────────────┘
```

## 参数调优

### 信号检测参数

编辑 `config/config.yaml`：

```yaml
signal:
  volume_threshold: 2.0      # 成交量倍数
  price_threshold: 0.003     # 价格波动阈值
  lookback_seconds: 60       # 历史窗口
  trigger_window: 5          # 触发窗口
```

**调优建议：**

- **更激进**（更多信号）：降低阈值
  ```yaml
  volume_threshold: 1.5
  price_threshold: 0.002
  ```

- **更保守**（更少但更强信号）：提高阈值
  ```yaml
  volume_threshold: 3.0
  price_threshold: 0.005
  ```

### 交易参数

```yaml
trading:
  trade_amount: 10           # 每次投入金额
  max_slippage: 0.02         # 最大滑点

polymarket:
  max_entry_price: 0.75      # 最高买入价
  take_profit: 0.88          # 止盈价
  stop_loss_ratio: 0.5       # 止损比例
```

**策略调整：**

- **激进策略**：更高入场价，更低止盈
  ```yaml
  max_entry_price: 0.80
  take_profit: 0.85
  ```

- **保守策略**：更低入场价，更高止盈
  ```yaml
  max_entry_price: 0.70
  take_profit: 0.90
  ```

## 生产运行

### 前置检查清单

- [ ] 已在测试模式运行至少 1 小时
- [ ] 观察到信号检测正常工作
- [ ] 确认使用专用测试钱包
- [ ] 钱包余额 < 100 USDC
- [ ] RPC 节点连接稳定
- [ ] 理解所有风险

### 启动生产模式

```bash
# 激活虚拟环境
source venv/bin/activate

# 生产模式
python src/main.py
```

### 后台运行

使用 `screen` 或 `tmux`：

```bash
# 使用 screen
screen -S polymarket-bot
python src/main.py
# 按 Ctrl+A, D 分离会话

# 重新连接
screen -r polymarket-bot

# 或使用 tmux
tmux new -s polymarket-bot
python src/main.py
# 按 Ctrl+B, D 分离会话

# 重新连接
tmux attach -t polymarket-bot
```

### 使用 systemd（推荐生产环境）

创建服务文件 `/etc/systemd/system/polymarket-bot.service`：

```ini
[Unit]
Description=Polymarket Arbitrage Bot
After=network.target

[Service]
Type=simple
User=handora
WorkingDirectory=/home/handora/Project/polygamer/polymarket-thinker2
Environment="PATH=/home/handora/Project/polygamer/polymarket-thinker2/venv/bin"
ExecStart=/home/handora/Project/polygamer/polymarket-thinker2/venv/bin/python src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl enable polymarket-bot
sudo systemctl start polymarket-bot

# 查看状态
sudo systemctl status polymarket-bot

# 查看日志
sudo journalctl -u polymarket-bot -f
```

## 日志分析

### 查看实时日志

```bash
# 交易日志
tail -f logs/trades.log

# 信号日志
tail -f logs/signals.log

# 错误日志
tail -f logs/errors.log

# 所有日志
tail -f logs/*.log
```

### 日志格式

**交易日志示例：**
```
2026-02-21 14:30:15 | INFO | BUY executed: 13.33 shares @ $0.7500
2026-02-21 14:33:42 | INFO | Partial exit successful: PnL = $1.73
```

**信号日志示例：**
```
2026-02-21 14:30:10 | INFO | Signal detected: BULLISH | Volume: 2.34x | Price change: 0.45% | Price: $51234.56
```

### 分析脚本

```bash
# 统计今日信号数
grep "Signal detected" logs/signals.log | grep "$(date +%Y-%m-%d)" | wc -l

# 统计今日交易数
grep "BUY executed" logs/trades.log | grep "$(date +%Y-%m-%d)" | wc -l

# 计算今日 PnL
grep "PnL" logs/trades.log | grep "$(date +%Y-%m-%d)" | awk '{sum+=$NF} END {print sum}'
```

## 故障排查

### 问题：无法连接 Binance WebSocket

**症状：**
```
[ERROR] WebSocket error: ...
[WARNING] WebSocket connection closed, reconnecting...
```

**解决方案：**
1. 检查网络连接
2. 确认防火墙未阻止 WebSocket 连接
3. 尝试使用代理

### 问题：找不到 Polymarket 市场

**症状：**
```
[WARNING] No active BTC 5-minute market found
```

**原因：**
- Polymarket 可能暂时没有活跃的 5 分钟 BTC 市场
- 市场可能已接近结束

**解决方案：**
- 等待新市场创建（通常每 5 分钟）
- 检查 Polymarket 网站确认市场存在

### 问题：交易执行失败

**症状：**
```
[ERROR] Failed to buy YES token: ...
```

**检查清单：**
1. 钱包 USDC 余额是否充足
2. 钱包 MATIC 余额是否足够支付 gas
3. RPC 节点是否正常响应
4. 私钥格式是否正确（0x 开头，66 字符）

### 问题：RPC 节点超时

**症状：**
```
[ERROR] RPC timeout
```

**解决方案：**
1. 切换到备用 RPC 节点
2. 升级到付费 RPC 计划
3. 使用多个 RPC 节点负载均衡

## 性能优化

### 1. 降低延迟

```yaml
# 使用更短的触发窗口
signal:
  trigger_window: 3  # 从 5 秒降到 3 秒
```

### 2. 提高信号质量

```yaml
# 增加历史窗口，获得更准确的基线
signal:
  lookback_seconds: 120  # 从 60 秒增加到 120 秒
```

### 3. 优化 RPC 性能

- 使用专用付费节点
- 配置多个备用节点
- 考虑运行本地 Polygon 节点

## 安全最佳实践

### 1. 钱包安全

```bash
# 加密私钥
python src/core/wallet.py

# 在 .env 中使用加密密钥
ENCRYPTION_KEY=your_encryption_key_here
```

### 2. 资金管理

- 每日检查钱包余额
- 设置每日亏损限制
- 定期提取利润

### 3. 监控告警

设置监控脚本：

```bash
#!/bin/bash
# monitor.sh

# 检查进程是否运行
if ! pgrep -f "python src/main.py" > /dev/null; then
    echo "Bot is not running!" | mail -s "Alert: Bot Down" your@email.com
fi

# 检查错误日志
ERROR_COUNT=$(grep "ERROR" logs/errors.log | grep "$(date +%Y-%m-%d)" | wc -l)
if [ $ERROR_COUNT -gt 10 ]; then
    echo "Too many errors: $ERROR_COUNT" | mail -s "Alert: High Error Rate" your@email.com
fi
```

添加到 crontab：

```bash
# 每 5 分钟检查一次
*/5 * * * * /path/to/monitor.sh
```

## 高级功能

### 回测（开发中）

```bash
# 使用历史数据回测策略
python scripts/backtest.py --start 2026-01-01 --end 2026-02-01
```

### 多市场支持（开发中）

```yaml
# 支持多个交易对
markets:
  - symbol: btcusdt
    enabled: true
  - symbol: ethusdt
    enabled: false
```

### Telegram 通知（开发中）

```yaml
notifications:
  telegram:
    enabled: true
    bot_token: YOUR_BOT_TOKEN
    chat_id: YOUR_CHAT_ID
```

## 支持

遇到问题？

1. 查看 [README.md](README.md)
2. 检查 `logs/errors.log`
3. 提交 Issue 到 GitHub
4. 加入社区讨论

## 更新日志

### v1.0.0 (2026-02-21)

- ✅ 币安 WebSocket 实时数据流
- ✅ 放量突破信号检测
- ✅ Polymarket 市场自动扫描
- ✅ 自动交易执行
- ✅ 止损止盈管理
- ✅ 实时监控界面
- ✅ 完整日志系统
- ✅ 测试模式支持
