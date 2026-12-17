# 扩展 ARPES viewer：添加自己实验室的 loader，定制工具面板

*[English version](EXTENDING_en.md)*

*技术文档，独立于[用户指南](USER_GUIDE_zh.md)。适用于 ARPES viewer v1.4.x。*

这份文档写给想让程序**读自己实验室的数据**、或者想**在工具面板上加入自己的功能**的用户。
两部分各自独立，可以只读需要的那一部分：

- **[第一部分 添加自己实验室的 loader](#第一部分-添加自己实验室的-loader)**：程序如何识别和读取一个文件，
  代码应该放在哪里，要不要改主 loader（不需要），以及 Scienta (SES) 和 MBS 分析器的快速做法。
- **[第二部分 定制工具面板、添加自定义功能](#第二部分-定制工具面板添加自定义功能)**：按钮的布局在哪里改，
  一个新按钮要碰哪几个文件；最后以把 GitHub 上另一个项目（PyARPES）里的 Richardson–Lucy
  反卷积做成一个按钮为例，完整走一遍（**只是示例，程序里并没有加入这个功能**）。

本文用到的模板代码都在 [`docs/extending/templates/`](extending/templates/) 里，可以直接复制修改。
文中所有截图取自运行中的程序，数据是 `devtools/demo_data.py` 生成的**模拟数据**。

## 目录

- [0 开始之前](#0-开始之前)
- [第一部分 添加自己实验室的 loader](#第一部分-添加自己实验室的-loader)
  - [1.1 程序如何读取一个文件](#11-程序如何读取一个文件)
  - [1.2 需要改主 loader 吗？](#12-需要改主-loader-吗)
  - [1.3 代码放在哪里：两种方式](#13-代码放在哪里两种方式)
  - [1.4 Scienta 分析器（SES）：十几行](#14-scienta-分析器ses十几行)
  - [1.5 MBS 分析器：补上文件里没有的光子能量](#15-mbs-分析器补上文件里没有的光子能量)
  - [1.6 其它格式：通用模板与 NxsScan 的填法](#16-其它格式通用模板与-nxsscan-的填法)
  - [1.7 推荐的代码格式（检查清单）](#17-推荐的代码格式检查清单)
  - [1.8 检查与测试](#18-检查与测试)
- [第二部分 定制工具面板、添加自定义功能](#第二部分-定制工具面板添加自定义功能)
  - [2.1 工具面板的布局写在哪里](#21-工具面板的布局写在哪里)
  - [2.2 改布局：移动按钮、改标签页、加一个自己的标签页](#22-改布局移动按钮改标签页加一个自己的标签页)
  - [2.3 一个新功能要碰哪几个地方](#23-一个新功能要碰哪几个地方)
  - [2.4 实例：把 PyARPES 的 Richardson–Lucy 反卷积做成一个按钮](#24-实例把-pyarpes-的-richardsonlucy-反卷积做成一个按钮)
  - [2.5 更复杂的功能：自己的窗口](#25-更复杂的功能自己的窗口)

---

## 0 开始之前

**安装方式。** 要改代码，请用源码方式安装，这样改动立即生效：

```bash
git clone https://github.com/DingPei1995/ARPES-viewer.git
cd ARPES-viewer
pip install -e ".[test]"      # 程序本身 + pytest
python ARPES_viewer.py         # 启动
python -m pytest               # 全部测试，不需要显示器
```

用 `pip install arpes-viewer` 装的用户，也可以不改程序本身，把自己的 loader 放在自己的文件夹里
（[§1.3 方式 B](#13-代码放在哪里两种方式)）。

**代码的分层。** 程序按*依赖*分成三层，新代码放在哪一层就决定了它能 import 什么
（详见[开发者说明](DEVELOPER.md)）：

| 文件夹 | 内容 | 能否 import Qt |
|---|---|---|
| `arpes_viewer/loader/` | 读取数据：每个线站一个 reader（`beamlines/`），共用的格式（`formats/`） | **不能** |
| `arpes_viewer/tools/` | 算法：k 转换、拟合、平滑、导数…… | **不能** |
| `arpes_viewer/ui/`、`arpes_viewer/app.py` | 窗口、按钮、对话框 | 可以 |

`test/test_imports.py` 会检查 `loader/` 和 `tools/` 没有 import Qt。这样算法和 reader 可以在
没有图形界面的脚本里、在 AI 智能体的 MCP 服务器里直接使用和测试。

**许可。** 本程序只限非商业使用（见 [README](../README.md#terms-of-use-citation-and-licence)）。
官方发布的 loader 只覆盖公共大科学装置；**个人实验室自己的设备格式，由用户自己按本文添加。**
从别的项目借代码时请注意对方的许可证（[§2.4](#24-实例把-pyarpes-的-richardsonlucy-反卷积做成一个按钮)
里有一个具体例子）。

---

## 第一部分 添加自己实验室的 loader

### 1.1 程序如何读取一个文件

![从文件到数据集：registry 依优先级询问每个 loader，第一个认领文件的 loader 返回一个 NxsScan](images/extending_loader_flow.png)

1. 在 **Load data...** 窗口里选好文件后，`loader/registry.py` 的 `detect()` 按 **priority**
   从高到低依次问每个 loader：`can_open(path)`——这个文件是你的吗？
2. 第一个回答"是"的 loader 负责这个文件：`list_entries()` 列出文件里有哪些数据集（只读结构，
   不读数据），用户点开时 `load()` 读出数据，返回一个 **`NxsScan`**（`loader/scan.py`）。
3. 从 `NxsScan` 往后的一切——Loader 窗口里的坐标轴顺序与扫描轴含义、自动裁掉中途停止的扫描、
   所有查看器和工具、保存、实验日志、AI 智能体——都是程序统一完成的，**与是哪个 loader 读的无关**。

所以添加一个实验室，**只需要写图中橙色的那一个类**。

现有 loader 的优先级（数字越大越先被询问）：

| priority | loader |
|---|---|
| 100 | 本程序自己保存的 `.nxs`（自描述，永远优先） |
| 22 | Elettra APE、BESSY One Cube / One Square、SOLARIS URANOS（SES，靠文件头里的 `Location` 区分） |
| 21 | SOLEIL CASSIOPEE spin（MBS `.krx` / `.txt`） |
| 20 | SOLEIL CASSIOPEE（Scienta `.txt`） |
| 10–15 | ANTARES、MAESTRO、Diamond、ALBA、SGM4、I09…… |
| 12 | MAX IV Bloch——同时也是**任何没人认领的 SES 文件**的兜底 reader |

**建议实验室的 loader 用 25–30**，排在所有线站前面；前提是 `can_open` 足够严格，只认领自己的文件。

### 1.2 需要改主 loader 吗？

**不需要。** 主 loader（`registry.py` 的 `detect` / `load` / `apply_options`、Loader 窗口
`ui/launcher/loader_dialog.py`）是按"任何满足接口的对象"写的，新 reader 注册进去就会自动出现在：

- Loader 窗口的 **Reader** 下拉框（名字取自 `name`）和"Detected: …"提示里；
- 文件对话框的类型过滤（取自 `patterns`）；
- Experiment info、实验日志、保存、AI 智能体的 `L.add_files` 等所有地方。

唯一需要动的现有文件，是在 `registry.py` 的一个元组里加上模块名（方式 A），或者一行都不改（方式 B）。

### 1.3 代码放在哪里：两种方式

**方式 A：放进程序里（推荐，便于和组里共享、跟着 git 走）。**

1. 把模板复制到 `arpes_viewer/loader/beamlines/`，例如 `mylab_scienta.py`；
2. 在 `arpes_viewer/loader/registry.py` 末尾的 `_install_default_loaders()` 里加上模块名：

```python
    beamlines = ("antares", "cassiopee", "cassiopee_spin", "maestro", "alba",
                 "diamond", "i09", "maxiv", "ape", "bessy", "solaris", "sgm4",
                 "mylab_scienta")                      # <- 只加这一项
```

每个模块是单独 import 的，一个模块出错只会给出警告，不会让其它 reader 失效。

**方式 B：放在自己的文件夹里，一行程序代码都不改。**

reader 模块在被 import 时会自己调用 `register(...)`。所以只要在启动程序之前 import 它即可。
用模板里的 [`my_launcher.py`](extending/templates/my_launcher.py)：

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mylab_scienta  # noqa: F401  -- 你的 reader 模块，import 即注册
import mylab_mbs      # noqa: F401

from arpes_viewer.app import main
sys.exit(main())
```

```
D:\MyLab\arpes_readers\
    my_launcher.py        <- 以后用 python my_launcher.py 启动
    mylab_scienta.py
    mylab_mbs.py
```

优点：`git pull` 或 `pip install -U arpes-viewer` 升级程序时完全不会碰到你的代码。
注意：MCP 服务器（`arpes-viewer-mcp`，给 AI 智能体用）是另一个进程，它不会经过你的启动脚本；
要让智能体也能读你的格式，用方式 A，或者同样写一个启动脚本，先 import 你的模块再调用
`arpes_viewer.agent.server.main()`。

### 1.4 Scienta 分析器（SES）：十几行

SES 在任何实验室写出的都是同样三种格式——Igor `.ibw`（cut 与各种扫描）、`.zip`（偏转器 map）、
多 region 的 `.txt`——`loader/formats/ses.py` 已经全部能读，包括 run-mode 表里的电机扫描和光子能量扫描。
实验室的 reader 只需要**起个名字，并说明哪些文件是自己的**。区分的依据是采集电脑写进每个文件头的
`Location`（SES 里 *Setup → Location* 设置），或者分析器序列号 `Instrument`。

> 怎样看自己文件的 `Location`：不写任何代码，先用 **Load data...** 打开一个文件（它会被兜底的
> MAX IV Bloch reader 读出来），选中后点 **Experiment info**，在过滤框里输入 `Location`。

完整模板：[`templates/mylab_scienta.py`](extending/templates/mylab_scienta.py)

```python
from __future__ import annotations

import re

from arpes_viewer.loader.formats.ses import SESLoader
from arpes_viewer.loader.registry import register

_LOCATION = re.compile(r"my\s*lab", re.IGNORECASE)     # EDIT: 你的 Location
_INSTRUMENTS = ("DA30L_0000-00000",)                     # EDIT: 可选，分析器序列号


class MyLabScientaLoader(SESLoader):
    name = "My lab (Scienta)"          # Reader 下拉框里显示的名字
    description = "Scienta SES files from <your lab>: .ibw, .zip, .txt."
    patterns = ("*.ibw", "*.zip", "*.txt")
    reads_text = True                  # 也读 .txt 导出；False 则只读 .ibw/.zip
    priority = 25                      # 高于所有线站的 SES reader（最高 22）
    facility = "My lab"                # 写入 info["facility"]
    prefix = "MYLAB_"

    def claims(self, header: dict) -> bool:
        """header：文件的 [SES] 键值，都是文本。"""
        return bool(_LOCATION.search(header.get("Location", ""))) or \
            header.get("Instrument", "").strip() in _INSTRUMENTS


register(MyLabScientaLoader())
```

`SESLoader` 自己完成了 `can_open`（先确认是 SES 文件，再调用你的 `claims`）、`list_entries` 和
`load`；光子能量（`Excitation Energy`）、通能、透镜模式、温度等也已经从文件头读进 `info`。
现有的 `loader/beamlines/solaris.py`、`bessy.py` 就是这样写的，可作参照。

### 1.5 MBS 分析器：补上文件里没有的光子能量

MBS A-1 的 `.krx`（二进制）和 `.txt`（文本导出）由 `loader/beamlines/cassiopee_spin.py` 读取：
cut、偏转器 map、自旋 EDC，按文件头区分。MBS 文件**不记录光子能量、功函数和样品角度**，所以
实验室 reader 真正要做的是：**认出自己的文件，并补上实验室知道而文件不知道的东西**——例如氦灯的谱线。

完整模板：[`templates/mylab_mbs.py`](extending/templates/mylab_mbs.py)

```python
from __future__ import annotations

from arpes_viewer.loader.beamlines.cassiopee_spin import (
    CassiopeeSpinLoader, load_mbs, read_krx, read_mbs_text)
from arpes_viewer.loader.registry import register

PHOTON_ENERGY_EV = 21.2182     # He I α；He II α 是 40.8133
WORK_FUNCTION_EV = 4.35        # 你的分析器的功函数（由金的费米边定出）


def _header(path: str) -> dict:
    frames = read_krx(path) if path.lower().endswith(".krx") \
        else read_mbs_text(path)
    return frames[0][0]


class MyLabMBSLoader(CassiopeeSpinLoader):
    name = "My lab (MBS)"
    description = "MBS A-1 files from <your lab>: .krx or .txt, He lamp."
    patterns = ("*.krx", "*.txt")
    priority = 25                  # 先于 CASSIOPEE 的 MBS reader（21）

    def claims(self, header: dict) -> bool:
        """MBS 不写 Location：用你们设置里固定不变的某个字段。
        return True 表示认领所有 MBS 文件（你的电脑上从不出现别处的 MBS 数据时可以这样）。"""
        return header.get("MBS A1Soft", "").startswith("LV 2016")

    def can_open(self, path: str) -> bool:
        if not super().can_open(path):        # 先确认是 MBS 文件
            return False
        try:
            return self.claims(_header(path))
        except Exception:
            return False

    def load(self, path: str, entry: str = None, progress=None):
        scan = load_mbs(path, progress=progress)
        scan.info.update({
            "facility": "My lab",
            "photon_energy_eV": PHOTON_ENERGY_EV,
            "work_function_eV": WORK_FUNCTION_EV,
            "light_source": "He I alpha",
        })
        return scan


register(MyLabMBSLoader())
```

上面 `claims` 的判断（`MBS A1Soft` 以 `LV 2016` 开头）只是占位，请换成你们设备上固定不变的某个字段。

能量轴保持**动能**：费米能级由数据本身用 **Fermi edge fit** 确定，这比假设的功函数可靠。
`photon_energy_eV` 和 `work_function_eV` 这两个名字是 k 转换、芯能级检查等工具会去找的键
（[§1.6 的表](#16-其它格式通用模板与-nxsscan-的填法)）。

载入后的效果——三个文件分别被三个实验室 reader 认出，补上的字段出现在 Experiment info 里：

![Loader 窗口：Detected: 1 × My lab (HDF5), 1 × My lab (MBS), 1 × My lab (Scienta)](images/extending_loader_detected.png)

![Experiment info：facility = My lab，photon_energy_eV = 21.2182，work_function_eV = 4.35](images/extending_loader_info.png)

### 1.6 其它格式：通用模板与 NxsScan 的填法

格式既不是 SES 也不是 MBS（自研采集程序、HDF5、文本、`.npz`……）时，从
[`templates/mylab_generic.py`](extending/templates/mylab_generic.py) 开始。它读一个虚构的简单
HDF5 布局，结构就是每个 reader 都要做的三件事：

```python
class MyLabLoader(Loader):
    name = "My lab (HDF5)"
    description = "Cuts and deflector maps from <your lab>, as HDF5 files."
    patterns = ("*.h5", "*.hdf5")
    priority = 30

    def can_open(self, path) -> bool:
        """便宜、严格、永不抛异常：打开，看一眼，关上。"""
        if not path.lower().endswith((".h5", ".hdf5")):
            return False
        try:
            with h5py.File(path, "r") as f:
                return "spectrum" in f and "energy" in f and "angle" in f
        except Exception:
            return False

    def list_entries(self, path) -> list:
        """文件里每个数据集一个 dict。只读形状，不读数据。"""
        with h5py.File(path, "r") as f:
            ndim = f["spectrum"].ndim
        return [{"entry": "spectrum", "kind": "Cut" if ndim == 2 else "Map",
                 "name": os.path.splitext(os.path.basename(path))[0],
                 "title": None, "start_time": None}]

    def load(self, path, entry=None, progress=None):
        return load_mylab(path)          # 返回 NxsScan


register(MyLabLoader())
```

`load_mylab` 的核心就是把数组和坐标轴放进 `NxsScan` 对应的槽位：

```python
    if spectrum.ndim == 2:                       # cut: value[angle, energy]
        scan = NxsScan(kind="cut")
        scan.x, scan.y = angle, energy
        scan.value = spectrum
        scan.labels = {"x": "Angle (deg)", "y": "Kinetic energy (eV)"}
    else:                                        # map: value[deflector, angle, energy]
        scan = NxsScan(kind="map")
        scan.x, scan.k, scan.z = deflector, angle, energy
        scan.y = scan.k
        scan.value = spectrum
        scan.labels = {"x": "Deflector angle (deg)", "k": "Angle (deg)",
                       "z": "Kinetic energy (eV)"}
        info["axis0.role"] = "angle"             # 第一轴是角度：可以做 k 转换
    scan.info.update(info)
```

**数组形状与坐标槽位**（唯一的权威是 `loader/scan.py` 的 `AXIS_SLOTS`）：

| kind | `value` 的形状 | 坐标轴槽位（按数组维度顺序） |
|---|---|---|
| `cut` | (角度, 能量) | `x`, `y` |
| `map` | (偏转器/极角, 狭缝角, 能量) | `x`, `k`, `z` |
| `kz_map` | (光子能量, 狭缝角, 能量) | `x`, `k`, `z` |
| `spem_1d` | (位置, 角度, 能量) | `x`, `y`, `z` |
| `spem_4d` | (y, x, 角度, 能量)，放在 `value4d` | `y`, `x`, `k`, `z` |
| `edc` / `mdc` / `spin_edc` | (能量或角度, 通道) | `x`, `y`；通道名放 `info["curve.channels"]` |

文件里的维度顺序不一样也没关系：用 `np.transpose` 调整成上表的顺序；或者先原样返回，
用户可以在 Loader 窗口的 **Axis order** 里调整。

**`labels` 写上单位**（`"Kinetic energy (eV)"`），查看器的坐标轴标题原样使用它。

**`info` 里有特殊含义的键**（其它键都会原样显示在 Experiment info 里，并随结果一起保存）：

| 键 | 含义 | 谁会用到 |
|---|---|---|
| `photon_energy_eV` | 光子能量 (eV) | k 转换、芯能级检查、计算能带 |
| `work_function_eV` | 功函数 (eV)，缺省 4.5 | 同上 |
| `SampleTemperature_K` | 样品温度 (K) | 费米边拟合、实验日志 |
| `axis0.role` | map 第一轴的含义：`angle`、`photon_energy`、`temperature`、`position`…（`registry.AXIS_ROLES`） | 只有 `angle` 才允许 k 转换 |
| `energy_reference` | `"kinetic"` 或说明已换算成 E − E_F | 显示与日志 |
| `facility`, `title`, `start_time` | 来源、标题、开始时间 | 列表、实验日志 |
| `pass_energy_eV`, `lens_mode` | 分析器设置 | Experiment info、日志 |
| `scan.no_angle_axis` / `scan.no_energy_axis` | 写一句原因：没有角度轴/能量轴 | 阻止无意义的 k 转换或费米拟合 |

**很大的文件**（几个 GB 的空间扫描）不要一次读进内存：参考 `loader/scan.py` 的 `LazyArray` /
`LazyCube` 和 `beamlines/maestro.py`。慢的 reader 可以接受 `progress(done, total, label)` 参数，
程序会在后台线程里读它并显示进度。

### 1.7 推荐的代码格式（检查清单）

- **一个实验室一个文件**，放在 `loader/beamlines/`，文件开头的 docstring 说明：哪台设备、
  哪些文件、各自读成什么 kind、根据什么认出文件（可仿照 `bessy.py` 开头的表格）。
- 结尾一行 `register(MyLoader())`；`__all__` 列出公开的名字。
- **不 import Qt**（`PyQt5`、`pyqtgraph`）。
- `can_open`：**便宜**（只读文件头）、**严格**（不认领别人的文件）、**永不抛异常**（出错返回 False）。
- `list_entries`：只读结构；出错返回 `[]`。
- `load`：失败时抛出说清楚原因的异常（`ValueError(f"{name}: ...")`），程序会把它显示给用户。
- 能复用就复用：SES 继承 `SESLoader`，MBS 用 `load_mbs`，NeXus 布局看 `formats/nexus_arpes.py`。
- 数值用 `float`；坐标轴是一维 `numpy` 数组，长度与数组对应维度一致。
- **写一个测试**（下一节），用代码生成一个小文件，不要把真实数据放进仓库。
- 在 `CHANGELOG.md` 当前版本的条目下写一句。

### 1.8 检查与测试

**用程序检查：** **Load data...** 选文件，看"Detected:"是否是你的 reader；双击打开数据，
看坐标轴和单位；**Experiment info** 里看补上的字段。

**写一个测试**（放在 `test/loaders/test_mylab.py`），以后升级程序时它会告诉你还能不能读：

```python
import h5py
import numpy as np

from arpes_viewer.loader import registry


def test_my_lab_cut(tmp_path):
    path = str(tmp_path / "cut.h5")
    with h5py.File(path, "w") as f:
        f["spectrum"] = np.ones((30, 40))
        f["angle"] = np.linspace(-15, 15, 30)
        f["energy"] = np.linspace(16, 17, 40)
        f.attrs["hv"] = 21.2182
    assert registry.detect(path).name == "My lab (HDF5)"
    scan = registry.load(path)
    assert scan.kind == "cut" and scan.value.shape == (30, 40)
    assert scan.info["photon_energy_eV"] == 21.2182
```

SES 和 MBS 文件的生成方法可以直接借用现有测试里的函数：`test/loaders/test_maxiv_loader.py`
的 `_write_ibw`、`test/loaders/test_bessy_solaris_loaders.py` 的 `_note`、
`test/loaders/test_cassiopee_spin.py` 的 `header` 和 `write_krx`。然后：

```bash
python -m pytest test/loaders/test_mylab.py      # 只跑自己的
python -m pytest                                 # 全部
```

---

## 第二部分 定制工具面板、添加自定义功能

### 2.1 工具面板的布局写在哪里

主窗口左边的工具面板完全由 `arpes_viewer/ui/launcher/main_window.py` 里的**两张表**生成，
不需要碰任何布局代码：

![主窗口：左侧工具面板的 Basic 标签页](images/main_window.png)

```python
#: 每个工具：动作名 -> (按钮文字, 鼠标悬停时的说明)
TOOLS = {
    "fermi": ("Fermi edge fit...", "Fit the Fermi edge: E_F and the resolution, ..."),
    "kcut":  ("k conversion (cut)...", "Convert a cut to momentum. ..."),
    ...
}

#: 布局：(标签页, ((小标题, (动作名, ...)), ...))，从上到下
TOOL_SECTIONS = (
    ("Basic", (
        ("2D && 3D \u2014 cuts, maps", ("fermi", "fscorr", "degrid", "detcorr")),
        ("2D only \u2014 cuts", ("background", "kcut", "corelevel")),
        ("3D only \u2014 maps", ("kmap", "kzalign", "kzconv", "bz")),
    )),
    ("Advanced", ( ... )),
    ("Figure", ( ... )),
)
```

- 标签页的顺序 = `TOOL_SECTIONS` 的顺序；按钮的顺序 = 元组里动作名的顺序。
- 小标题里的 `&&` 显示为 `&`（Qt 把单个 `&` 当作快捷键标记）。
- 一个动作名可以出现在多个标签页里（同一个功能放两处）。
- 按钮什么时候可用（变灰与否）由 `ui/launcher/list_actions.py` 的 `RULES` 决定，与位置无关。
- 面板宽度会自动适应最长的按钮文字。

### 2.2 改布局：移动按钮、改标签页、加一个自己的标签页

**例 1：把 "Smooth..." 从 Advanced 移到 Basic。** 从 Advanced 的元组里删掉 `"smooth"`，
加到 Basic 的某一行：

```python
        ("2D && 3D \u2014 cuts, maps", ("fermi", "fscorr", "degrid", "detcorr", "smooth")),
```

**例 2：改按钮文字。** 只改 `TOOLS` 里元组的第一项，动作名（字典的键）不要改：

```python
    "fermi": ("E_F fit...", "Fit the Fermi edge: ..."),
```

**例 3：加一个自己组里常用的标签页，放在第三位。**

```python
TOOL_SECTIONS = (
    ("Basic", ( ... )),
    ("Advanced", ( ... )),
    ("My lab", (
        ("Every day", ("fermi", "kcut", "kmap")),
        ("Our own tools", ("deconvolve",)),       # 自己的功能，见 2.4
    )),
    ("Figure", ( ... )),
)
```

效果如下（截图里的 *Deconvolve (energy)...* 就是 2.4 节的示例功能）：

![工具面板多了一个 My lab 标签页：Every day 与 Our own tools 两组按钮](images/extending_tool_panel.png)

**有几个测试固定了现有布局**，改布局后它们会失败，按新的布局改测试即可：
`test/ui/test_round_124.py`（`test_the_tool_panel_places_the_moved_tools`，检查标签页名字）、
`test/ui/test_gradient_and_self_energy.py`、`test/ui/test_pocket_window.py`（检查个别按钮在
Advanced 里）。`test/agent/test_catalog.py` 检查给 AI 智能体的参考文档是否最新，改完后运行
`python -m arpes_viewer.agent.catalog --write` 重新生成。

### 2.3 一个新功能要碰哪几个地方

![一个新按钮的五个地方：算法、按钮、可用规则、点击处理、给智能体的操作](images/extending_tool_wiring.png)

所有地方都用**同一个动作名**（下例是 `"deconvolve"`）连起来：

| # | 文件 | 写什么 |
|---|---|---|
| 1 | `tools/processing/<名字>.py`（或 `tools/spectra/`…） | 算法本身：输入 numpy 数组，输出 numpy 数组，**不 import Qt**，单独测试 |
| 2 | `ui/launcher/main_window.py` | `TOOLS` 加一项（按钮文字、说明），`TOOL_SECTIONS` 里放到某个位置 |
| 3 | `ui/launcher/list_actions.py` | `RULES` 加一项：选几行、接受哪些 kind、变灰时怎么说 |
| 4 | `app.py` | `run_list_action` 的 `handlers` 加一项，指向一个 `open_<名字>()` 函数 |
| — | `tools/runtime/naming.py` | 结果的名字标签：`TAGS` 与 `STEP_TAGS` 各加一项 |
| 5 | `ui/common/live.py`、`test/agent/test_live.py` | （建议）一个 `L.<名字>` 操作，让 AI 智能体也能用；然后重新生成 `agent/API.md` |

按钮的点击已经在 `app.SetConnect()` 里按动作名统一接好，可用/变灰也由 `update_tool_buttons()`
统一处理，这两处不用改。

### 2.4 实例：把 PyARPES 的 Richardson–Lucy 反卷积做成一个按钮

> **这只是示例，程序里并没有加入这个功能。** 下面的代码都运行过，截图就是它的运行结果
> （在一个临时副本里）。

**来源。** [PyARPES](https://github.com/chstan/arpes) 的 `arpes/analysis/deconvolution.py` 里有
`deconvolve_rl`：用高斯点扩散函数（PSF）对数据做 Richardson–Lucy 迭代反卷积，以消除能量分辨率的
展宽。本程序没有这个功能，适合作为例子。

**先看许可证。** PyARPES 是 **GPLv3**，本程序是 PolyForm Noncommercial；GPL 代码不能直接复制进
本程序再发布。正确的做法是：**按论文里的算法（Richardson 1972、Lucy 1974）自己重写**，在注释里
注明参考了哪个项目，而不是粘贴对方的代码。Richardson–Lucy 只有几行，重写也很容易；PyARPES 版本
依赖 xarray 和它自己的数据结构，本来也不能直接用在 numpy 数组上。（只在自己电脑上 import 已安装的
`arpes` 包私下调用是另一回事，但那样程序就多了一个很重的依赖，不推荐。）

#### 第 1 步：算法（不含 Qt）

新文件 `arpes_viewer/tools/processing/deconvolve.py`
（也在 [`templates/deconvolve.py`](extending/templates/deconvolve.py)）：

```python
"""tools/processing/deconvolve.py -- Richardson-Lucy deconvolution along one
axis. After PyARPES (github.com/chstan/arpes, arpes/analysis/deconvolution.py,
deconvolve_rl); written anew from Richardson (1972) and Lucy (1974).

Nothing in here imports Qt."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d

__all__ = ["richardson_lucy", "sigma_in_steps"]

FWHM_PER_SIGMA = 2.0 * np.sqrt(2.0 * np.log(2.0))      # 2.3548


def sigma_in_steps(fwhm: float, axis_values) -> float:
    """高斯的半高全宽（坐标轴单位）换算成以步长计的 sigma。"""
    step = abs(float(axis_values[1]) - float(axis_values[0]))
    return fwhm / FWHM_PER_SIGMA / step


def richardson_lucy(image, sigma: float, axis: int = -1,
                    iterations: int = 20) -> np.ndarray:
    """沿 axis 用宽 sigma（步长）的高斯做 Richardson-Lucy 反卷积。"""
    data = np.clip(np.nan_to_num(np.asarray(image, dtype=float)), 0.0, None)
    estimate = np.full_like(data, data.mean() if data.size else 0.0)
    for _ in range(int(iterations)):
        blurred = gaussian_filter1d(estimate, sigma, axis=axis, mode="nearest")
        ratio = data / np.maximum(blurred, 1e-12)
        estimate *= gaussian_filter1d(ratio, sigma, axis=axis, mode="nearest")
    return estimate
```

它的测试 `test/tools/test_deconvolve.py`——一条被高斯展宽的谱线，反卷积后应该变窄：

```python
import numpy as np
from scipy.ndimage import gaussian_filter1d

from arpes_viewer.tools.processing.deconvolve import richardson_lucy


def test_a_blurred_line_gets_narrower():
    line = np.zeros((3, 200)); line[:, 100] = 1000.0
    blurred = gaussian_filter1d(line, 4.0, axis=1) + 1.0
    sharp = richardson_lucy(blurred, 4.0, axis=1, iterations=30)
    width = lambda y: (y[0] > y[0].max() / 2).sum()
    assert width(sharp) < 0.7 * width(blurred)
```

#### 第 2 步：按钮（`ui/launcher/main_window.py`）

```python
TOOLS = {
    ...
    "deconvolve": ("Deconvolve (energy)...",
                   "Sharpen a cut along energy: Richardson-Lucy deconvolution "
                   "with a Gaussian of the energy resolution (after PyARPES)."),
}
```

再把 `"deconvolve"` 放进 `TOOL_SECTIONS` 的某一组，比如 Advanced 的 "2D only — cuts"，
或者 [2.2 例 3](#22-改布局移动按钮改标签页加一个自己的标签页) 那样的自己的标签页。

#### 第 3 步：什么时候可用（`ui/launcher/list_actions.py`）

```python
RULES = {
    ...
    # 一次一行，只接受 cut；变灰时提示 "Works on a cut ..."
    "deconvolve": ("one", frozenset({"cut"}), "a cut"),
}
```

第一项可以是 `"one"`、`"two"`、`"many"`（两个以上）、`"any"`、`"optional"`（可以什么都不选）、
`"none"`；第二项是接受的 kind（`PLANES` = cut 与所有 map，`CUBES` = 所有 map，`None` = 全部）。

#### 第 4 步：点击时做什么（`app.py`）

在 `run_list_action` 的 `handlers` 里加一行：

```python
        "deconvolve": open_deconvolution,
```

再加处理函数（放在 `open_stack_plot` 等函数旁边）：

```python
def open_deconvolution():
    """Richardson-Lucy deconvolution of the selected cut along energy
    (tools.processing.deconvolve); the result is a new row."""
    from PyQt5.QtWidgets import QInputDialog
    from arpes_viewer.tools.processing import process as P
    from arpes_viewer.tools.processing.deconvolve import (
        richardson_lucy, sigma_in_steps)
    from arpes_viewer.tools.runtime.naming import tagged
    from arpes_viewer.ui.viewers.widgets import MemoryData

    key = selected_key()
    if key is None:
        return None
    fwhm, ok = QInputDialog.getDouble(
        win, "Deconvolve (energy)", "Energy resolution, FWHM (meV):",
        20.0, 1.0, 500.0, 1)
    if not ok:
        return None
    data = load_dataset(key)
    try:
        if data.kind != "cut":
            QMessageBox.information(win, "Deconvolve", "Select a cut.")
            return None
        scan = data.scan
        iterations = 20
        values = richardson_lucy(scan.value,
                                 sigma_in_steps(fwhm / 1000.0, scan.y),
                                 axis=1, iterations=iterations)
        name = label_for(key)
        parameters = {"fwhm_meV": fwhm, "iterations": iterations}
        # 处理历史：结果的 info 里记下这一步和参数，保存后也还在
        info = P.record_step(dict(scan.info or {}),
                             P.Step("deconvolve", parameters, source=name))
        result = MemoryData("cut", (scan.x, scan.y), values,
                            dict(scan.labels or {}),
                            source_label=tagged(name, "deconvolve"),
                            parameters=parameters, prefix="deconv",
                            source_path=getattr(data, "path", ""),
                            source_info=info)
    finally:
        data.close()                 # 释放文件；结果是独立的副本
    return add_memory_dataset(result, result.source_label)
```

要点：

- `selected_key()` / `label_for(key)` / `load_dataset(key)`：当前选中的行、它的名字、读出的数据
  （`data.scan` 就是 loader 返回的 `NxsScan`，用完 `data.close()`）。
- 结果包装成 `MemoryData`，交给 `add_memory_dataset`：它在列表里加一行、立刻自动保存到会话文件夹，
  之后可以像测得的数据一样打开、继续处理、导出。**原数据不会被修改。**
- 结果的名字用 `naming.tagged(...)`：`"Gamma_cut_0001 [deconv]"`。在 `tools/runtime/naming.py`
  的 `TAGS` 里加 `("deconv", "deconvolved (Richardson-Lucy)")`（放在 `"bg"` 之后），
  `STEP_TAGS` 里加 `"deconvolve": "deconv"`；不加也能用，只是标签会显示成 `[deconvolve]`。
- 参数简单时用 `QInputDialog` 就够了；需要预览、多个参数时，见 [§2.5](#25-更复杂的功能自己的窗口)。

点击按钮后，列表里多了一行反卷积后的 cut（截图时 `naming.py` 里还没有加标签，所以显示为 `[deconvolve]`）：

![点击 Deconvolve (energy)... 之后，列表中新增 Gamma_cut_0001 [deconvolve] 一行](images/extending_tool_result.png)

反卷积前后（模拟数据，FWHM 取 30 meV，20 次迭代）——能带和费米边明显变锐：

| 原始 cut | 反卷积后 |
|---|---|
| ![反卷积前](images/extending_tool_before.png) | ![反卷积后](images/extending_tool_after.png) |

#### 第 5 步（建议）：让 AI 智能体也能用

本程序的 AI 智能体通过 `ui/common/live.py` 里的 `L.<名字>` 操作来驱动程序。仿照 `L.smooth`
加一个操作：

```python
    @operation("Processing")
    @_keeps_selection
    def deconvolve(self, name: str, fwhm: float, iterations: int = 20,
                   new_name: str = "") -> str:
        """Richardson-Lucy deconvolution of a cut along energy (tool panel,
        Deconvolve (energy)): a Gaussian of FWHM ``fwhm`` (eV). Returns the
        new row (tagged deconv)."""
        from arpes_viewer.tools.processing.deconvolve import (
            richardson_lucy, sigma_in_steps)
        data = self.data(name)
        if data.kind != "cut":
            raise ValueError(f"{name!r} is a {data.kind}: a cut is deconvolved")
        values = richardson_lucy(data.values, sigma_in_steps(fwhm, data.axes[1]),
                                 axis=1, iterations=iterations)
        return self._derive(name, values, data.axes, "deconvolve",
                            {"fwhm_eV": fwhm, "iterations": iterations}, new_name)
```

在 `test/agent/test_live.py` 里加一个测试（仿照其中 `L.smooth` 的用法），然后重新生成参考文档：

```bash
python -m arpes_viewer.agent.catalog --write    # 更新 arpes_viewer/agent/API.md
python -m pytest                                 # test_catalog 会检查它是最新的
```

#### 第 6 步：收尾

- `python -m pytest` 全部通过；
- `CHANGELOG.md` 当前版本的条目下写一句做了什么、为什么；
- 在 `arpes_viewer/tools/processing/README.md` 里简单说明算法和它的假设（例如：只沿能量方向、
  假设 PSF 是高斯、迭代次数过多会放大噪声）。

### 2.5 更复杂的功能：自己的窗口

需要预览、滑块或多个步骤时，写一个 `QDialog`，放在 `ui/panels/`。最简单的参照是
`ui/panels/ridge.py`（Ridge detection）：

- 构造函数接收 `[(name, data), ...]`；用 `app._load_selection(title, kinds)` 读出选中的行；
- 计算结果是 `MemoryData` 的列表，通过信号 `datasetsCreated = pyqtSignal(list)` 发出去；
- 在 `app.py` 里用 `_show_tool(dialog, datasets)` 打开它：结果自动加进列表，窗口关闭时自动释放数据。

```python
def open_deconvolution():
    from arpes_viewer.ui.panels.deconvolve import DeconvolveDialog
    datasets = _load_selection("Deconvolve", ("cut",))
    if not datasets:
        return None
    return _show_tool(DeconvolveDialog(datasets, win, default_colormap), datasets)
```

计算耗时较长时，用 `ui/common/jobs.py` 的 `run_blocking` 放到后台线程，界面不会卡住
（`ridge.py` 里有用法）。只作用于已打开的查看器、而不是列表里的行的功能，可以加到每个查看器的
**Functions** 菜单里：见 `ui/viewers/functions_menu.py` 的 `add_function`。

---

*相关文档：[开发者说明（代码布局与测试）](DEVELOPER.md) ·
[读取数据：技术参考](../arpes_viewer/loader/README.md) ·
[窗口：技术参考](../arpes_viewer/ui/README.md) ·
[分析：技术参考](../arpes_viewer/tools/README.md)*
