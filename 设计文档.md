---
## DSM Island 三模式改造 — 开发需求文档
---
### 一、项目概述

`island.py` 是一个 Windows 桌面悬浮窗（tkinter），圆角白色面板，置顶显示，可拖拽，鼠标悬停展开详情。

- 尺寸：收起 200×32，展开 260×226
- 依赖：`Pillow`（圆角背景）、`pywebview`（首次登录抓 Token，非必需）
- 资源：`DeepSeekMonitor.ico`（窗口图标）
- 配置：`%APPDATA%\DeepSeekMonitorWindows\config.json`
- 注意：同目录下 `taskcap.exe` 和 `app.exe` 不相关，不要动

---

### 二、现有代码结构

```
island.py
├── 顶层：颜色常量、尺寸常量、make_bg()（Pillow 圆角背景）
├── DeepSeek 配置：load() / save_cfg() / setup_dialog() / auto_capture_token()
├── DeepSeek API：g() / fb()（余额）/ fu()（用量）/ ftk()（数字格式化）
├── class Island:
│   ├── __init__()          → 创建窗口、Canvas、文字、绑定事件、启动刷新+时钟
│   ├── _bind() / _en() / _lv() / _dc()   → 悬停展开/延时收起
│   ├── _dbl()              → 双击刷新
│   ├── _anim()             → 展开/收起弹性动画（数学衰减）
│   ├── _expand() / _collapse()
│   ├── _detail()           → 展开面板绘制（余额、用量、模型统计）
│   ├── _refresh()          → 后台线程拉数据（每60秒）
│   ├── _upd() / _upd_text()
│   ├── _clock()            → 时钟（每1秒）
│   ├── _ds() / _dm()       → 拖拽
│   └── run()               → mainloop
├── if __name__ == "__main__" → Island().run()
```

---

### 三、改造需求：新增三种模式

**切换方式**：快捷键切换（不是右键菜单、不是按钮）：

| 快捷键 | 模式                      |
| ------ | ------------------------- |
| Ctrl+1 | 时间模式                  |
| Ctrl+2 | 性能监测模式              |
| Ctrl+3 | DeepSeek 用量模式（默认） |

默认启动时进入 DeepSeek 模式。切换模式时立刻刷新对应数据。

---

### 四、模式一：时间模式

- **收起态（200×32）**：时间字体放大到 14px 加粗，居中显示，左右无任何其他文字
- **悬停**：不展开，无任何反应
- **刷新**：仅时钟 1 秒更新，不拉任何网络数据，不调任何 API
- 纯看时间，极简

---

### 五、模式二：性能监测模式

#### 5.1 收起态（200×32）

从左到右三栏布局，紧凑一行：

| 位置                        | 显示内容              | 格式示例          |
| --------------------------- | --------------------- | ----------------- |
| 左边 (x≈12, anchor=w)      | CPU 占用率 + CPU 温度 | `CPU 23% 52°C` |
| 中间 (x=100, anchor=center) | 内存占用率            | `内存 45%`      |
| 右边 (x≈188, anchor=e)     | GPU 占用率 + GPU 温度 | `GPU 15% 62°C` |

- 字体：Microsoft YaHei UI, 8px
- 文字颜色：#162a40
- 2 秒刷新一次

#### 5.2 展开态（260×226）

展开面板从上到下依次显示（分隔线用 #e4e8ec）：

**CPU 区域：**

- 标题 `CPU`（灰色小字 #8a94a3, 8px bold）
- 左边：温度（如 `52°C`，橙色 #ef8400, 11px bold）
- 右边：占用率（如 `占用 23%`，深色 #162a40, 11px）
- 只显示总占用率，不需要各核心详情

**内存区域：**

- 标题 `内存`（灰色小字 8px bold）
- 进度条：背景 #e8ecf0，前景绿色 #22c55e（<80%）或红色 #ef4444（≥80%），高 10px
- 文字：`7.8 / 16.0 GB  (45%)`

**GPU 区域：**

- 标题 `GPU`
- 温度 + 占用率（和 CPU 同格式）
- 显存：`显存 2.1/8.0 GB`
- 无 NVIDIA 显卡时显示 `NVIDIA GPU 不可用`

**磁盘区域：**

- 标题 `磁盘占用率`
- 进度条 + 文字：`C:  234.5/512.0 GB  (45%)`（和内存同格式）

**网络区域：**

- 标题 `网络`
- 左边：`↓ 1.2 MB/s`，右边：`↑ 0.3 KB/s`

#### 5.3 性能数据获取方式

**CPU 占用率**：`psutil.cpu_percent(interval=0.2)`（取整）
**CPU 温度**：

- 优先：`psutil.sensors_temperatures()` 遍历取第一个有效值
- 备用：`wmic /namespace:\\root\wmi PATH MSAcpi_ThermalZoneTemperature get CurrentTemperature`（返回开尔文/10，转摄氏度：`K/10 - 273.15`）
- 都失败显示 `N/A`

**内存**：`psutil.virtual_memory()` → `.percent` / `.used` / `.total`

**GPU（NVIDIA）**：`pynvml`（nvidia-ml-py 包）

- 占用率：`nvmlDeviceGetUtilizationRates(handle).gpu`
- 温度：`nvmlDeviceGetTemperature(handle, NVML_TEMPERATURE_GPU)`
- 显存：`nvmlDeviceGetMemoryInfo(handle)` → `.total` / `.used`（字节转 GB）

**GPU（非 NVIDIA）**：对应区域显示 `N/A` 或 `不可用`，不崩溃

**磁盘**：`psutil.disk_usage("C:")` → `.percent` / `.used` / `.total`

**网络速率**：`psutil.net_io_counters()`，记录上次采样值，差值除以时间间隔得到速率，自动格式化 B/s → KB/s → MB/s

**刷新频率**：性能数据每 2 秒刷新一次

---

### 六、模式三：DeepSeek 用量模式

**完全保留现有逻辑不动**。只在新架构中通过 mode 分支隔离，确保切换到 DeepSeek 模式时行为与原来一致。

---
