# 快速参考卡

## 🚀 快速启动

```bash
# 1. 设置环境
./setup.sh

# 2. 配置 .env
vim .env  # 添加 POLYGON_RPC_URL 和 PRIVATE_KEY

# 3. 测试运行
python src/main.py --dry-run

# 4. 生产运行
python src/main.py
```

## 📁 项目结构

```
src/
├── binance/          # 币安数据源
├── polymarket/       # Polymarket 交易
├── core/             # 核心系统
└── main.py           # 主程序

config/               # 配置文件
tests/                # 单元测试
logs/                 # 日志文件
```

## ⚙️ 关键配置

### 信号参数 (config/config.yaml)

```yaml
signal:
  volume_threshold: 2.0      # 成交量倍数
  price_threshold: 0.003     # 价格波动 (0.3%)
```

### 交易参数

```yaml
trading:
  trade_amount: 10           # 每次金额 (USDC)

polymarket:
  max_entry_price: 0.75      # 最高买入价
  take_profit: 0.88          # 止盈价
  stop_loss_ratio: 0.5       # 止损比例 (50%)
```

### 风控参数

```yaml
risk:
  max_positions: 3           # 最大持仓数
  daily_loss_limit: 50       # 每日亏损限制
```

## 🔧 常用命令

### 运行

```bash
# 测试模式
python src/main.py --dry-run

# 生产模式
python src/main.py

# 指定配置文件
python src/main.py --config custom_config.yaml
```

### 测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行特定测试
pytest tests/test_signal_detector.py -v

# 查看覆盖率
pytest --cov=src tests/
```

### 日志

```bash
# 实时查看交易日志
tail -f logs/trades.log

# 实时查看信号日志
tail -f logs/signals.log

# 实时查看错误日志
tail -f logs/errors.log

# 查看所有日志
tail -f logs/*.log
```

### 分析

```bash
# 统计今日信号数
grep "Signal detected" logs/signals.log | grep "$(date +%Y-%m-%d)" | wc -l

# 统计今日交易数
grep "BUY executed" logs/trades.log | grep "$(date +%Y-%m-%d)" | wc -l

# 查看最近 10 条交易
tail -10 logs/trades.log
```

## 📊 监控指标

### 终端界面显示

- **Binance Ws Latency**: WebSocket 延迟
- **Btc Price**: 当前 BTC 价格
- **Poly Price**: Polymarket 市场价格
- **Signals Detected**: 检测到的信号数
- **Trades Executed**: 执行的交易数
- **Success Rate**: 交易成功率
- **Total Pnl**: 总盈亏
- **Active Positions**: 当前持仓数

## 🔐 安全检查清单

- [ ] 使用专用测试钱包
- [ ] 钱包余额 < 100 USDC
- [ ] 私钥未硬编码
- [ ] .env 文件在 .gitignore 中
- [ ] 已设置每日亏损限制
- [ ] 已设置最大持仓数

## 🐛 故障排查

### WebSocket 连接失败

```bash
# 检查网络连接
ping stream.binance.com

# 检查防火墙
sudo ufw status
```

### RPC 节点超时

```bash
# 测试 RPC 连接
curl -X POST $POLYGON_RPC_URL \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}'
```

### 交易失败

```bash
# 检查钱包余额
python -c "from web3 import Web3; w3 = Web3(Web3.HTTPProvider('$POLYGON_RPC_URL')); print(w3.eth.get_balance('YOUR_ADDRESS'))"

# 查看错误日志
tail -20 logs/errors.log
```

## 📈 性能优化

### 降低延迟

1. 使用付费 RPC 节点（Alchemy/Infura）
2. 减少 `trigger_window` (5s → 3s)
3. 优化网络连接

### 提高信号质量

1. 增加 `lookback_seconds` (60s → 120s)
2. 提高 `volume_threshold` (2.0 → 3.0)
3. 调整 `price_threshold`

### 提高成功率

1. 降低 `max_entry_price` (0.75 → 0.70)
2. 检查市场流动性
3. 优化入场时机

## 🔄 后台运行

### 使用 screen

```bash
# 创建会话
screen -S polymarket-bot

# 运行程序
python src/main.py

# 分离会话: Ctrl+A, D

# 重新连接
screen -r polymarket-bot

# 列出所有会话
screen -ls
```

### 使用 tmux

```bash
# 创建会话
tmux new -s polymarket-bot

# 运行程序
python src/main.py

# 分离会话: Ctrl+B, D

# 重新连接
tmux attach -t polymarket-bot

# 列出所有会话
tmux ls
```

### 使用 systemd

```bash
# 启动服务
sudo systemctl start polymarket-bot

# 停止服务
sudo systemctl stop polymarket-bot

# 重启服务
sudo systemctl restart polymarket-bot

# 查看状态
sudo systemctl status polymarket-bot

# 查看日志
sudo journalctl -u polymarket-bot -f
```

## 📚 文档链接

- **README.md**: 项目介绍和快速开始
- **USAGE.md**: 详细使用指南
- **ARCHITECTURE.md**: 技术架构文档
- **SUMMARY.md**: 项目实现总结

## 🆘 获取帮助

1. 查看文档：README.md, USAGE.md
2. 检查日志：logs/errors.log
3. 运行测试：pytest tests/ -v
4. 提交 Issue：GitHub Issues

## 💡 最佳实践

1. **从小额开始**: 10-50 USDC
2. **先测试模式**: 运行 --dry-run 至少 1 小时
3. **持续监控**: 定期查看日志和指标
4. **设置限制**: 配置止损和持仓限制
5. **记录数据**: 保存日志用于分析
6. **定期检查**: 每日检查钱包和 PnL

## ⚠️ 风险提示

- 仅使用可承受损失的资金
- 加密货币交易存在高风险
- 技术故障可能导致损失
- 市场价格可能剧烈波动
- 作者不对任何损失负责

## 📞 紧急操作

### 立即停止交易

```bash
# 找到进程
ps aux | grep "python src/main.py"

# 终止进程
kill -9 <PID>

# 或使用 systemd
sudo systemctl stop polymarket-bot
```

### 紧急平仓

```python
# 手动平仓脚本（待实现）
python scripts/emergency_close.py
```

### 检查当前状态

```bash
# 查看最近日志
tail -50 logs/trades.log

# 检查持仓
grep "Position opened" logs/trades.log | tail -5

# 计算 PnL
grep "PnL" logs/trades.log | awk '{sum+=$NF} END {print sum}'
```

---

**版本**: 1.0.0
**更新**: 2026-02-21
**状态**: ✅ 可用
