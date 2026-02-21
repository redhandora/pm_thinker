# Polymarket Arbitrage Bot

币安信号驱动的 Polymarket 套利系统，通过监听 BTC 价格的放量突破信号，在 Polymarket 的 5 分钟预测市场中执行自动化交易。

## 功能特性

- **实时信号检测**: 监听币安 BTC 交易数据，检测放量突破模式
- **自动市场扫描**: 自动发现并跟踪 Polymarket 的 5 分钟 BTC 价格预测市场
- **智能交易执行**: 基于信号强度和市场条件自动执行交易
- **风险管理**: 内置止损/止盈机制和仓位管理
- **实时监控**: Rich 终端界面显示实时指标和系统状态
- **完整日志**: 交易、信号、错误和性能日志分类记录

## 系统架构

```
src/
├── binance/              # 币安数据源
│   ├── websocket_client.py   # WebSocket 客户端
│   └── signal_detector.py    # 信号检测器
├── polymarket/           # Polymarket 交易
│   ├── market_scanner.py     # 市场扫描器
│   ├── trader.py             # 交易执行
│   └── position_manager.py   # 仓位管理
├── core/                 # 核心模块
│   ├── config.py             # 配置管理
│   ├── logger.py             # 日志系统
│   ├── metrics.py            # 指标追踪
│   └── wallet.py             # 钱包安全
└── main.py               # 主程序
```

## 安装

### 1. 克隆仓库

```bash
git clone <repository-url>
cd polymarket-thinker2
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
cp config/.env.example .env
```

编辑 `.env` 文件，填入必要的配置：

```bash
# Polygon RPC 节点（推荐使用 Alchemy 或 Infura）
POLYGON_RPC_URL=https://polygon-mainnet.g.alchemy.com/v2/YOUR_API_KEY

# 交易钱包私钥（仅用于测试的小额钱包！）
PRIVATE_KEY=0x...

# 可选：备用 RPC 节点
POLYGON_RPC_BACKUP=https://polygon-rpc.com
```

### 4. 配置参数

编辑 `config/config.yaml` 调整交易参数：

```yaml
signal:
  volume_threshold: 2.0      # 成交量倍数阈值
  price_threshold: 0.003     # 价格波动阈值 (0.3%)

trading:
  trade_amount: 10           # 每次交易金额（USDC）

risk:
  max_positions: 3           # 最大同时持仓数
  daily_loss_limit: 50       # 每日最大亏损（USDC）
```

## 使用方法

### 测试模式（推荐首次运行）

```bash
python src/main.py --dry-run
```

测试模式会：
- 连接币安 WebSocket 接收实时数据
- 检测交易信号
- 扫描 Polymarket 市场
- **不执行真实交易**

### 生产模式

```bash
python src/main.py
```

⚠️ **警告**: 生产模式会执行真实交易，请确保：
1. 已在测试模式下验证系统运行正常
2. 使用专用测试钱包（余额 < 100 USDC）
3. 理解所有风险

## 安全建议

### 1. 钱包隔离

**永远不要使用主钱包！** 创建专用测试钱包：

```bash
# 检查钱包余额
python -c "from web3 import Web3; w3 = Web3(Web3.HTTPProvider('YOUR_RPC_URL')); print(w3.eth.get_balance('YOUR_ADDRESS'))"
```

### 2. 私钥加密（可选）

```bash
python src/core/wallet.py
```

按提示加密私钥，然后在 `.env` 中使用加密密钥。

### 3. RPC 节点选择

推荐使用付费专用节点以获得最佳性能：

- **Alchemy** ($49/月): 330 请求/秒
- **Infura** ($50/月): 100 请求/秒
- **QuickNode** ($49/月): 专用端点

## 监控与日志

### 实时监控

运行时会显示实时终端界面，包括：
- Binance 连接状态和 BTC 价格
- Polymarket 市场价格
- 信号检测统计
- 交易执行记录
- 实时 PnL

### 日志文件

```
logs/
├── trades.log          # 交易记录
├── signals.log         # 信号触发记录
├── errors.log          # 错误日志
└── performance.log     # 性能指标
```

查看实时日志：

```bash
tail -f logs/trades.log
tail -f logs/signals.log
```

## 测试

运行单元测试：

```bash
pytest tests/ -v
```

测试信号检测器：

```bash
pytest tests/test_signal_detector.py -v
```

## 工作原理

### 1. 信号检测

系统监听币安 BTC 交易数据，检测以下条件：

- **放量突破**: 最近 5 秒成交量 > 过去 60 秒平均成交量的 2 倍
- **价格波动**: 价格变化 > 0.3%
- **方向判断**: 根据价格趋势判断多空方向

### 2. 市场匹配

检测到信号后，系统会：

1. 扫描 Polymarket 查找活跃的 5 分钟 BTC 价格预测市场
2. 验证市场流动性和价格条件
3. 检查当前仓位限制

### 3. 交易执行

满足条件时执行交易：

- **入场**: 价格 < 0.75 时买入 YES token
- **止盈**: 价格达到 0.88 时卖出 50%
- **止损**: BTC 价格回调超过 50% 时全部平仓

### 4. 风险控制

- 最大同时持仓数限制
- 每日亏损上限
- 滑点保护
- 流动性检查

## 性能优化

### 降低延迟

1. **使用专用 RPC 节点**: 避免公共节点的速率限制
2. **WebSocket 连接**: 实时数据流，无轮询延迟
3. **异步处理**: 并发处理多个任务

### 提高成功率

1. **调整信号参数**: 根据回测结果优化阈值
2. **增加流动性检查**: 避免滑点过大
3. **时间窗口优化**: 在市场开始后 1-2 分钟入场

## 常见问题

### Q: 为什么没有检测到信号？

A: 检查以下几点：
- 币安 WebSocket 是否正常连接（查看终端状态）
- 信号阈值是否过高（尝试降低 `volume_threshold`）
- 市场波动是否足够（需要明显的价格波动）

### Q: 为什么找不到 Polymarket 市场？

A: 可能原因：
- 当前没有活跃的 5 分钟 BTC 市场
- 市场已接近结束（< 10 分钟）
- API 连接问题

### Q: 交易执行失败怎么办？

A: 检查：
- 钱包 USDC 余额是否充足
- RPC 节点是否正常响应
- 私钥配置是否正确
- 查看 `logs/errors.log` 获取详细错误信息

## 风险提示

⚠️ **重要警告**:

1. **市场风险**: 预测市场价格可能与预期不符
2. **技术风险**: WebSocket 断连、RPC 故障可能导致错过交易
3. **滑点风险**: 流动性不足可能导致实际成交价格偏离
4. **时间风险**: 信号到执行的延迟可能影响收益
5. **资金风险**: 仅使用可承受损失的资金

**建议**:
- 从小额开始（10-50 USDC）
- 持续监控系统运行
- 定期检查日志和性能
- 设置合理的止损限制

## 开发路线图

- [ ] 回测系统
- [ ] 多市场支持（ETH, SOL 等）
- [ ] 机器学习信号优化
- [ ] Telegram 通知
- [ ] Web 监控面板
- [ ] 策略回测框架

## 贡献

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License

## 免责声明

本软件仅供教育和研究目的。使用本软件进行交易的所有风险由用户自行承担。作者不对任何损失负责。
