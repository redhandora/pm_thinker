# 技术架构文档

## 系统概览

Polymarket 套利系统是一个事件驱动的异步交易系统，通过监听币安市场数据，在 Polymarket 预测市场中执行自动化交易。

## 核心组件

### 1. 数据流架构

```
Binance WebSocket → Signal Detector → Market Scanner → Trader → Position Manager
                         ↓                                ↓
                    Metrics System                   Risk Controls
                         ↓                                ↓
                    Logger System                    Exit Logic
```

### 2. 模块详解

#### 2.1 Binance WebSocket Client (`binance/websocket_client.py`)

**职责：**
- 维持与币安 WebSocket 的持久连接
- 接收实时交易数据流
- 处理连接断开和重连逻辑

**关键特性：**
- 自动重连机制（最多 5 次重试）
- 心跳保活（30 秒超时）
- 异步消息处理

**数据格式：**
```json
{
  "e": "aggTrade",
  "E": 1234567890000,
  "s": "BTCUSDT",
  "a": 12345,
  "p": "50000.00",
  "q": "0.1",
  "T": 1234567890000,
  "m": true
}
```

#### 2.2 Signal Detector (`binance/signal_detector.py`)

**职责：**
- 分析交易数据流
- 检测放量突破模式
- 生成交易信号

**算法逻辑：**

```python
# 1. 计算基线成交量（过去 60 秒平均）
baseline_volume = sum(volumes_60s) / 60

# 2. 计算最近成交量（最近 5 秒）
recent_volume = sum(volumes_5s) / 5

# 3. 计算成交量比率
volume_ratio = recent_volume / baseline_volume

# 4. 计算价格变化
price_change = (max_price - min_price) / min_price

# 5. 判断信号
if volume_ratio > threshold_volume and price_change > threshold_price:
    signal = "BULLISH" if last_price > first_price else "BEARISH"
```

**信号冷却：**
- 防止重复信号：10 秒冷却期
- 避免过度交易

#### 2.3 Market Scanner (`polymarket/market_scanner.py`)

**职责：**
- 扫描 Polymarket API 查找活跃市场
- 筛选 BTC 5 分钟预测市场
- 提取市场元数据

**API 端点：**
```
GET https://gamma-api.polymarket.com/markets
  ?active=true
  &closed=false
  &limit=100
```

**筛选条件：**
1. 标题包含 "bitcoin" 或 "btc"
2. 标题包含 "price" 或 "above" 或 "below"
3. 结束时间在 0-10 分钟内

**返回数据：**
```python
{
    'condition_id': '0x...',
    'token_id': '0x...',
    'question': 'Will BTC be above $51,000 at 14:35?',
    'current_price': 0.6234,
    'end_time': '2026-02-21T14:35:00Z',
    'volume': 1234.56,
    'liquidity': 5678.90
}
```

#### 2.4 Trader (`polymarket/trader.py`)

**职责：**
- 执行买入/卖出订单
- 与 Polymarket CLOB 交互
- 管理订单生命周期

**依赖：**
- `py-clob-client`: Polymarket 官方 Python SDK
- Web3: 以太坊/Polygon 链交互

**订单类型：**
- GTC (Good Till Cancelled): 持续有效直到成交或取消

**买入逻辑：**
```python
# 计算购买数量
size = amount_usdc / max_price

# 创建订单
order = OrderArgs(
    token_id=token_id,
    price=max_price,      # 限价
    size=size,            # 数量
    side="BUY",
    order_type=OrderType.GTC
)

# 提交订单
result = await client.create_order(order)
```

#### 2.5 Position Manager (`polymarket/position_manager.py`)

**职责：**
- 跟踪所有开仓位
- 执行止损/止盈逻辑
- 计算 PnL

**仓位数据结构：**
```python
@dataclass
class Position:
    token_id: str
    entry_price: float          # 入场价格
    amount: float               # 持仓数量
    signal_price: float         # 信号触发时的 BTC 价格
    entry_time: float
    stop_loss_price: float      # 止损价格
    take_profit_price: float    # 止盈价格
    partial_exit_done: bool     # 是否已部分平仓
```

**退出逻辑：**

1. **止盈（Take Profit）**
   ```python
   if current_poly_price >= 0.88 and not partial_exit_done:
       sell_amount = position.amount * 0.5  # 卖出 50%
       execute_sell(sell_amount, price=0.88)
       partial_exit_done = True
   ```

2. **止损（Stop Loss）**
   ```python
   stop_loss_price = signal_price * (1 - 0.5%)  # 回调 50%
   if current_btc_price <= stop_loss_price:
       execute_sell(position.amount, price=current_poly_price * 0.95)
       close_position()
   ```

3. **时间退出（Time Exit）**
   - 市场结束前 1 分钟强制平仓（待实现）

### 3. 配置系统 (`core/config.py`)

**设计模式：**
- 单例模式
- 环境变量 + YAML 配置
- 点号访问路径（`config.get('binance.symbol')`）

**配置层级：**
```
Environment Variables (.env)
    ↓
YAML Config (config.yaml)
    ↓
Config Object (runtime)
```

**优先级：**
1. 环境变量（敏感信息）
2. YAML 配置（业务参数）
3. 默认值（代码中定义）

### 4. 日志系统 (`core/logger.py`)

**日志分类：**

| 日志类型 | 文件 | 用途 |
|---------|------|------|
| Trade | `trades.log` | 交易执行记录 |
| Signal | `signals.log` | 信号触发记录 |
| Error | `errors.log` | 错误和异常 |
| Performance | `performance.log` | 性能指标 |

**日志格式：**
```
2026-02-21 14:30:15 | INFO | module:function:line - message
```

**日志轮转：**
- 每日轮转
- 保留 30 天（交易/信号/错误）
- 保留 7 天（性能）

### 5. 指标系统 (`core/metrics.py`)

**实时指标：**

```python
@dataclass
class Metrics:
    # 连接指标
    binance_ws_latency: float
    rpc_latency: float
    last_binance_update: float

    # 市场数据
    current_btc_price: float
    current_poly_price: float

    # 信号指标
    signals_detected: int
    signal_strength: float

    # 交易指标
    trades_executed: int
    trades_successful: int
    trades_failed: int

    # 仓位指标
    active_positions: int
    total_pnl: float
    daily_pnl: float
```

**计算指标：**
- 成功率：`trades_successful / trades_executed * 100`
- 运行时间：`current_time - uptime_start`
- 连接状态：`current_time - last_update < 5s`

## 数据流详解

### 1. 信号检测流程

```
1. WebSocket 接收交易数据
   ↓
2. 添加到历史缓冲区（60 秒）
   ↓
3. 添加到最近缓冲区（5 秒）
   ↓
4. 计算成交量比率
   ↓
5. 计算价格变化
   ↓
6. 检查阈值条件
   ↓
7. 生成信号（如果满足条件）
   ↓
8. 触发交易流程
```

### 2. 交易执行流程

```
1. 接收信号
   ↓
2. 检查仓位限制
   ↓
3. 扫描 Polymarket 市场
   ↓
4. 验证市场条件
   - 价格 < 0.75
   - 流动性充足
   - 时间窗口合适
   ↓
5. 执行买入订单
   ↓
6. 记录仓位
   ↓
7. 更新指标
   ↓
8. 写入日志
```

### 3. 风控检查流程

```
每次 WebSocket 更新时：
   ↓
1. 更新当前 BTC 价格
   ↓
2. 遍历所有开仓位
   ↓
3. 对每个仓位：
   - 检查止盈条件
   - 检查止损条件
   - 检查时间条件
   ↓
4. 执行退出逻辑（如果触发）
   ↓
5. 更新 PnL
   ↓
6. 记录日志
```

## 异步架构

### 事件循环设计

```python
async def main():
    # 创建主事件循环
    loop = asyncio.get_event_loop()

    # 启动后台任务
    tasks = [
        asyncio.create_task(websocket_client.connect()),
        asyncio.create_task(market_scanner.periodic_scan()),
        asyncio.create_task(display_updater.run())
    ]

    # 等待所有任务
    await asyncio.gather(*tasks)
```

### 并发任务

| 任务 | 频率 | 优先级 |
|------|------|--------|
| WebSocket 接收 | 实时 | 高 |
| 信号检测 | 每笔交易 | 高 |
| 市场扫描 | 30 秒 | 中 |
| 风控检查 | 每笔交易 | 高 |
| UI 更新 | 1 秒 | 低 |

## 性能优化

### 1. 内存管理

**缓冲区大小：**
```python
trade_history = deque(maxlen=600)    # 60 秒 × 10 trades/sec
recent_trades = deque(maxlen=50)     # 5 秒 × 10 trades/sec
```

**优势：**
- 固定内存占用
- O(1) 插入和删除
- 自动淘汰旧数据

### 2. 网络优化

**WebSocket 优化：**
- 持久连接（避免重复握手）
- 二进制压缩（如果支持）
- 心跳保活（减少重连）

**RPC 优化：**
- 连接池
- 请求批处理
- 超时控制（3 秒）

### 3. 计算优化

**信号检测：**
- 增量计算（不重新计算整个历史）
- 提前退出（条件不满足时）
- 缓存中间结果

## 错误处理

### 1. 网络错误

```python
try:
    await websocket.recv()
except websockets.ConnectionClosed:
    logger.warning("Connection closed, reconnecting...")
    await reconnect()
except asyncio.TimeoutError:
    logger.warning("Timeout, sending ping...")
    await websocket.ping()
```

### 2. 交易错误

```python
try:
    result = await trader.buy_yes_token(...)
except InsufficientBalanceError:
    logger.error("Insufficient balance")
    metrics.record_trade(success=False)
except OrderRejectedError:
    logger.error("Order rejected")
    metrics.record_trade(success=False)
```

### 3. 数据错误

```python
try:
    price = float(trade_data['p'])
except (KeyError, ValueError, TypeError):
    logger.error("Invalid trade data")
    return None
```

## 安全设计

### 1. 私钥管理

**加密存储：**
```python
# 使用 Fernet 对称加密
key = Fernet.generate_key()
f = Fernet(key)
encrypted = f.encrypt(private_key.encode())
```

**环境变量：**
- 私钥不硬编码
- 使用 `.env` 文件
- `.env` 在 `.gitignore` 中

### 2. 资金安全

**余额检查：**
```python
if balance > 0.1:  # MATIC
    raise ValueError("Wallet balance too high!")
```

**交易限制：**
- 最大单笔金额
- 最大持仓数
- 每日亏损限制

### 3. 输入验证

**配置验证：**
```python
if not private_key.startswith('0x') or len(private_key) != 66:
    raise ValueError("Invalid private key format")
```

**价格验证：**
```python
if price <= 0 or price > 1:
    raise ValueError("Invalid price")
```

## 测试策略

### 1. 单元测试

**测试覆盖：**
- 信号检测逻辑
- 配置加载
- 数据验证
- 计算函数

**示例：**
```python
def test_volume_spike_detection():
    detector = SignalDetector(volume_threshold=2.0)
    # 模拟正常交易
    for i in range(60):
        detector.process_trade(normal_trade)
    # 模拟放量突破
    signal = detector.process_trade(spike_trade)
    assert signal is not None
    assert signal['signal'] == 'BULLISH'
```

### 2. 集成测试

**测试场景：**
- WebSocket 连接和断开
- 市场扫描和数据提取
- 完整交易流程（dry-run）

### 3. 压力测试

**测试项目：**
- 高频交易数据处理
- 并发订单执行
- 长时间运行稳定性

## 部署架构

### 开发环境

```
Local Machine
├── Python 3.8+
├── Virtual Environment
├── .env (local config)
└── logs/ (local logs)
```

### 生产环境

```
Server (VPS/Cloud)
├── systemd service
├── Log rotation
├── Monitoring (optional)
└── Backup (optional)
```

### 推荐配置

**最低配置：**
- CPU: 1 核
- RAM: 512 MB
- 网络: 稳定连接
- 存储: 1 GB

**推荐配置：**
- CPU: 2 核
- RAM: 2 GB
- 网络: 低延迟（< 50ms）
- 存储: 10 GB

## 监控和告警

### 关键指标

1. **系统健康：**
   - WebSocket 连接状态
   - RPC 节点响应时间
   - 内存使用率

2. **交易性能：**
   - 信号检测频率
   - 交易成功率
   - 平均 PnL

3. **风险指标：**
   - 当前持仓数
   - 每日亏损
   - 最大回撤

### 告警规则

```python
# WebSocket 断连超过 1 分钟
if time.time() - last_update > 60:
    alert("WebSocket disconnected")

# 交易失败率超过 50%
if failure_rate > 0.5:
    alert("High failure rate")

# 每日亏损超过限制
if daily_loss > daily_loss_limit:
    alert("Daily loss limit exceeded")
    stop_trading()
```

## 扩展性设计

### 1. 多市场支持

```python
class MultiMarketBot:
    def __init__(self):
        self.markets = {
            'BTC': BTCMarketHandler(),
            'ETH': ETHMarketHandler(),
            'SOL': SOLMarketHandler()
        }

    async def run(self):
        tasks = [
            market.run() for market in self.markets.values()
        ]
        await asyncio.gather(*tasks)
```

### 2. 策略插件

```python
class Strategy(ABC):
    @abstractmethod
    async def should_enter(self, signal, market):
        pass

    @abstractmethod
    async def should_exit(self, position, market):
        pass

# 使用
bot = ArbitrageBot(strategy=VolumeBreakoutStrategy())
```

### 3. 数据持久化

```python
# 使用 SQLite 存储历史数据
class TradeDatabase:
    def save_trade(self, trade):
        self.conn.execute(
            "INSERT INTO trades VALUES (?, ?, ?, ?)",
            (trade.timestamp, trade.price, trade.amount, trade.pnl)
        )
```

## 未来优化方向

1. **机器学习信号优化**
   - 使用历史数据训练模型
   - 动态调整阈值参数

2. **多链支持**
   - 支持其他 L2（Arbitrum, Optimism）
   - 跨链套利机会

3. **高级风控**
   - 动态仓位管理
   - 波动率调整
   - 相关性分析

4. **性能提升**
   - C++ 扩展（关键路径）
   - GPU 加速（信号处理）
   - 分布式部署

## 参考资料

- [Polymarket API 文档](https://docs.polymarket.com/)
- [py-clob-client GitHub](https://github.com/Polymarket/py-clob-client)
- [Binance WebSocket API](https://binance-docs.github.io/apidocs/spot/en/#websocket-market-streams)
- [Web3.py 文档](https://web3py.readthedocs.io/)
