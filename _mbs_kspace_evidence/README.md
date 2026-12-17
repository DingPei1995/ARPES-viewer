# MBS A1（ANTARES, A-1 #0028, CALIB#28）偏转模式：角度 → k 技术总结

> 本文件夹是从 A1Soft 安装目录（`D:\Codes\A1Soft`，CALIB#28）中提取的证据包，只含文本标定文件、VI 可读字符串、分析脚本与 Python 实现；
> **不含** A1Soft 的 VI / DLL 二进制（MBS 专有软件）。目录：
> - `calib/` 标定文件原样拷贝（LENS/DEFL 只拷了 PE010，同一模式各 PE 只差 ×PE 缩放）
> - `vi_strings/` 用 `scripts/vi_strings.py` 从 VI 中解压出的标签/注释/公式节点文本；`vi_grep_search_result.txt` 为全 VI 关键词检索结果
> - `scripts/` `vi_strings.py`、`vi_grep.py`、`deflector.py`、`geometry.py`（来自 `_lens_pe_study`，`deflector.py` 依赖未包含的 `a1calib.py`，仅作参考）
> - `mbs_kspace.py` 第 5 节公式的正/逆变换实现


数据来源：`d:\Codes\A1Soft`（A1Soft 编译版 LabVIEW + `CALIB#28` 标定文件 + `_lens_pe_study` 分析脚本）。
VI 是编译过的二进制，**读不到程序框图的接线**；VI 的证据是用 [vi_strings.py](scripts/vi_strings.py) 解压后读到的标签、注释和公式节点文本（提取结果放在 [scratch/](vi_strings/)）。

> [!IMPORTANT]
> 程序包里**没有** angle→k 的子 VI、公式节点或脚本（第 4 节）。下面第 5 节的公式是根据硬件结构和标定方式**推出来的**，不是 MBS 原文。哪些是确认的事实、哪些是推断，我都分别标出来了。

---

## 1. 偏转方式

**结论（确认）：纯静电八极偏转器，样品、狭缝和分析器都不动。另外有一个机械 LAC 执行器，它只是修正项，不用来扫描角度。**

| 证据 | 文件 |
|---|---|
| 8 路偏转电源 `O64 O65 O66 O67 O60 O61 O62 O63`（`DEFL` 通道 0–7），另有 `LACX`、`LACY`（通道 8、9） | [HighA1L4.txt](calib/INSTR/HighA1L4.txt) |
| `XYToOctArr.vi` 的输入是 `DeflX`、`DeflY`、`Theta`，输出 `OctArray`；注释：*"Octupole drive unit"*、*"X direction is OctArr(0)"*、*"Elements 4-7 shall be simply the negative of 0-3."* | [XYToOctArr.txt](vi_strings/XYToOctArr.vi.strings.txt) |
| `MakeMapArray.vi`：*"Uses separate adressable DAC:s for all Octupole elements"*；*"Lens Angle Correction LAC(R)=R\*LACR+R^3\*LACR3"* | [MakeMapArray.txt](vi_strings/MakeMapArray.vi.strings.txt) |
| `LensDither.vi` / `LAC Control.vi`：*"POLARITY convention: The LAC actuator moves OUTWARD from the flange at POSITIVE Level!"*；`ShowMapTable.vi`：*"LACOffset is mm, + is pushing lens."* | scratch 中对应的 txt |
| A-1 手册：*"Angular Scan"* 在垂直狭缝方向约 ±15°，**不需要转样品** | [geometry.py](scripts/geometry.py#L13-L15) |

- **LAC** 推动透镜，把透镜轴在样品处平移，0.603 V 对应 1 mm，限幅 ±6.725 V。它的作用是让偏转时样品上的观测点不动，**不改变角度坐标**。在 Spat 模式下 `OctMult = 0`，二维扫描只靠 LAC 完成。
- **DeflX 和 DeflY 的对称性：**
  - 八极偏转器有 8 重对称，DeflX、DeflY 进同一个 `XYToOctArr.vi`，DEFL 表也只有**一个** `Multiplier(Ek)` 列，没有单独的 Y 系数。所以按设计两轴正交、标度相同。
  - `Theta` 输入可以把偏转坐标系整体旋转一个角度。它的值和接线都读不到；`LACConst` 的注释里也提到 *"rotation to properly move lens axis in X direction when having rotated double motors"*。
  - 实际上**只标定了 X**（见 2.2 节 *"Adjust Multiplier(Ek) to get correct X Scale"*）。ANTARES 的所有 region 文件里 `DeflY = 0`，[slit_focus_schematic.py](scripts/slit_focus_schematic.py#L296-L297) 也写明 *"DeflY is not used"*。如果你的数据里用了 DeflY，它的标度只是按设计假定和 X 相同，没有经过标定。

## 2. 透镜表与角度定义

### 2.1 沿狭缝方向的角 φ（A1Soft 里叫 "Y Angle"）：线性标度，不随 DeflX 变化

- 透镜表头写的是 `Name Angle(Degrees)`、`LensScale 0.73`（单位 mm/°，在狭缝面上）。每个模式一个常数，和 Ek、PE、DeflX 都无关。见 [L4Ang0d8PE010.txt](calib/LENS/L4Ang0d8PE010.txt#L1-L2)。各模式的值：Ang0d8 0.73、MAng0d7 0.70、Ang1d6 1.55、Ang3d9 4.15。
- 像素换算成角度：

$$\varphi\,[^\circ] = \frac{j - j_c}{\mathrm{CMagn}\cdot \mathrm{LensScale}}$$

  其中 `CMagn = 30.2447 px/mm`（[MainCamPar.txt](calib/DET/MainCamPar.txt)），狭缝长 `hSlit = 25 mm`（[AnalyserPar.txt](calib/ANALYSER/AnalyserPar.txt)）。L4Ang0d8 下约 0.0453°/px。
- 零点有明确规定：`MakeLScaleClust.vi` 写 *"By definition, the CenterY is 0 angle or position!"*、*"ScaleMin = ScaleOffset"*；`HdrToScaleClust.vi` 写 *"The 0,0 pixel shall be in the centre of the image!!"*。
- `DeflMax = hSlit/LensScale`（GenAcqTE.vi）。
- **没有找到角度方向的非线性表或多项式**。`DET\XTablePE*.txt` 是 X 像素 → 小数值的表，数值和 PE 成正比（PE10 时约 ±0.006，PE100 时约 ±0.055），所以是**能量**修正（XTAB，狭缝/探测器曲率），不是角度修正。

### 2.2 偏转角 θ（DeflX）：电压对 DeflX 线性，比例系数只依赖 Ek

- `FileReadDefl.vi`：*"The Defl table contains info to convert an angle or distance to deflection voltages, as a function of kinetic energy."*
- `ShowMapTable.vi`：*"1) Adjust LensScale using Y Angle. 2) Adjust Multiplier(Ek) to get correct X Scale"*。也就是说，先用狭缝方向的角度定出 LensScale，再调 Multiplier，让 X（偏转）方向的标度和它一致。
- 模型（见 [deflector.py](scripts/deflector.py#L34-L41)，依据 `MakeMapArray.vi` 的注释）：

  `s = DeflX·Multiplier(R)`，八极电压 `V_oct = s·OctMult`（`OctMult = PE/10`），其中 `R = Ek/PE`。
- DEFL 表的列是 `Ek Multiplier OctMult Row3 Row4 L3Mod L4Mod LACConst LACR LACR3`，见 [DL4Ang0d8PE010.txt](calib/DEFL/DL4Ang0d8PE010.txt)。八极电压里**没有 DeflX 的高次项**。唯一的三次项 `LACR3` 只出现在 LAC（机械平移）里。
- `L3Mod`、`L4Mod` 按 `CMod·|XDefl|` 加到 L3、L4 上，用来让偏转后像重新聚焦到狭缝上。它们不改变角度标度，但在标定点之间的过渡区（例如 Ang0d8、hν = 95 eV）会让大 DeflX 时的像变模糊。

### 2.3 对四个选项的判断

| 选项 | 判断 |
|---|---|
| 球坐标/欧拉角 `kx = k0 sinθ cosφ, ky = k0 sinφ` | 软件里**没有**任何地方体现这种两轴不对等的结构 |
| 径向对称 `α = √(θ²+φ²)` | **最符合**（推断）：透镜轴对称、八极偏转器 8 重对称、X 标度被调成和 Y 一致，[geometry.py G2](scripts/geometry.py#L29-L34) 也把接收区当作圆锥 `θ_slit² + θ_perp² ≤ 15²` |
| 正切投影 `tanθ, tanφ` | 文件里**没有证据**；A1Soft 的两个轴都只是"线性 mm 或电压 ÷ 常数" |
| `φ(DeflX)` 的缩放或畸变修正 | **软件里没有**：LensScale 不随 DeflX 变，Multiplier 只随 Ek 变 |

> [!WARNING]
> A1Soft 只保证两件事：轴上（小角度）的标度正确，以及 X 和 Y 的标度一致。大角度时透镜真实的径向映射（像面位置 ∝ α、sin α 还是 tan α）在包里**没有任何信息**。另外，标定得到的 LensScale 比名义值大 22 %（0.73 对 0.6 mm/°），说明标度本身有 5–20 % 量级的不确定度。建议在 `kspace.py` 里留一个可调的角度缩放因子。

## 3. 正负号、坐标系与单位

| 项 | 结论 | 证据 |
|---|---|---|
| DeflX、DeflY 单位 | 角度模式下是**度**（存的是 region 参数，不是电压）；Spat 模式下是 mm | [deflector.py L27](scripts/deflector.py#L27)，[CalRegs.txt](calib/UTILITY/CalRegs.txt) 中的 `DeflX 0.5000000` 等 |
| XScaleMin/Max/Mult | TCP/头文件里的 `XScale*` 是**狭缝方向的角轴**（度；名字取透镜表头 `Angle(Degrees)`），关于 0 对称（中心像素 = 0°）。`EScale*` 是能量轴 | a1direct.py L91-L95，MakeLScaleClust.vi |
| 偏转扫描（DeflMap）的轴 | `X Direction: DeflX`、`Y Direction: DeflY`，步长和起点都以度为单位 | DeflMapProcessor.vi，[MapClust.txt](calib/MAPFiles/MapClust.txt) |
| 实验室取向（ANTARES） | 狭缝水平、沿样品台 **ST**；DeflX 垂直于狭缝、沿 **SZ**；光束在 ST–SN 平面内，入射角 45° | [slit_focus_schematic.py L296](scripts/slit_focus_schematic.py#L296)，memo_text.py L150, L163 |
| DeflX > 0、φ > 0 对应哪个发射方向 | **文件里确定不了**。只知道八极的 X 方向是 `OctArr(0)` = O64 电源，以及 LAC 正电平向外推。电极的物理朝向、电子的偏转符号、探测器像素 0 在狭缝哪一端，都没有写 | XYToOctArr.vi，LensDither.vi |

> [!TIP]
> 符号可以测出来，见 memo_text.py L180-L181：样品偏焦 +Δz 时，在 DeflX = −10°、0、+10° 下沿 SZ 扫一条边，边缘的视位移是 Δz·tanθ，斜率的符号就给出 DeflX 对应 +SZ 还是 −SZ。φ 的符号用 ST 平移或一个已知的不对称能带特征来确认。

## 4. 内置的转 k 公式

**没有。** 我用 [vi_grep.py](scripts/vi_grep.py) 对全部 `.vi/.ctl` 的可读文本（包括解压后的程序框图、前面板和公式节点）搜索了 `momentum|kspace|kpar|theta|phi|tan(|sin(|asin|atan|0.512|DeflY|radial|distort`。结果：

- 没有出现 `k`、`momentum`、`0.512`。
- 唯一和角度相关的公式节点在 `RGen.vi`：一个 Rodrigues 旋转矩阵，用于自旋矢量（BAngle），**和角度转 k 无关**。原文：
  ```
  r11 = cos(T)+ux**2*(1-cos(T)) ; r12 = ux*uy*(1-cos(T))-uz*sin(T) ; r13 = ux*uz*(1-cos(T))+uy*sin(T) ;
  r21 = ux*uy*(1-cos(T))+uz*sin(T) ; r22 = cos(T)+uy**2*(1-cos(T)) ; r23 = uy*uz*(1-cos(T))-ux*sin(T) ;
  r31 = ux*uz*(1-cos(T))-uy*sin(T) ; r32 = uy*uz*(1-cos(T))+ux*sin(T); r33 = cos(T)+uz**2*(1-cos(T)) ;
  ```
- `DeflParManip.vi` 里的 `DIS = DISC*SLCC*DC + DHZ` 等是自旋探测器偏转器的电压公式，不是 ARPES 用的。
- 所有 Python 脚本（`_lens_pe_study`、`_direct_control`、`_focus_alignment_protocol`、`EpicsServer`）里也没有 k 转换。

## 5. 给 `kspace.py`（`geometry="mbs"`）的公式

记号：θ = DeflX（垂直于狭缝，度），φ = 狭缝方向角（`XScale` 轴，度），两者都先乘 π/180。$k_0 = 0.5123\sqrt{E_k\,[\mathrm{eV}]}\ \text{Å}^{-1}$。

**推荐（径向对称，推断）：**

$$\alpha=\sqrt{\theta^2+\varphi^2},\qquad
\frac{k_x}{k_0}=\frac{\sin\alpha}{\alpha}\,\theta,\qquad
\frac{k_y}{k_0}=\frac{\sin\alpha}{\alpha}\,\varphi,\qquad
\frac{k_z}{k_0}=\cos\alpha$$

- $k_x$ 垂直于狭缝（DeflX 方向，ANTARES 上是 SZ），$k_y$ 平行于狭缝（ST）。
- DeflX = 0 时退化为标准的 $k_y = k_0\sin\varphi$。
- 和 Ishida & Shin, *Rev. Sci. Instrum.* **89**, 043903 (2018) 中偏转器型分析器的公式一致。
- 样品的 polar/tilt/azimuth 在这之后再乘旋转矩阵。

```python
import numpy as np

def mbs_angles_to_k(theta_deg, phi_deg, ek, scale=1.0, theta0=0.0, phi0=0.0):
    """theta = DeflX (perp. to slit), phi = slit angle; returns kx, ky, kz in 1/Å (analyser frame)."""
    th = np.radians(scale * (np.asarray(theta_deg) - theta0))
    ph = np.radians(scale * (np.asarray(phi_deg) - phi0))
    a = np.hypot(th, ph)
    sinc = np.sinc(a / np.pi)                 # sin(a)/a, safe at a = 0
    k0 = 0.5123 * np.sqrt(ek)
    return k0 * sinc * th, k0 * sinc * ph, k0 * np.cos(a)

def mbs_k_to_angles(kx, ky, ek):
    k0 = 0.5123 * np.sqrt(ek)
    kp = np.hypot(kx, ky)
    a = np.arcsin(np.clip(kp / k0, 0, 1))
    f = np.where(kp > 0, a / np.where(kp > 0, kp, 1), 1 / k0)
    return np.degrees(f * kx), np.degrees(f * ky)
```

**与透镜畸变有关的项（按文件内容）：**

- A1Soft 里**没有**随 DeflX 变化的角度畸变或缩放项：LensScale 是常数，Multiplier 只随 Ek 变化（样条插值，`Multiplier(R)` 的变化已经吸收在标定里）。
- 物理上的限制是**渐晕**，不是畸变：真实接收是半角 15° 的圆锥，所以 |DeflX| = 10° 时狭缝方向只剩 ±11.2° 可用（[geometry.py](scripts/geometry.py#L85-L90)）。建议在 `kspace.py` 里把 `θ² + φ² > 15²` 的区域当作无数据，而不是当作畸变去修正。
- 建议预留的参数：`scale`（整体角度标度，对应 LensScale 的不确定度）、`theta0/phi0`（零点）、DeflX 和 φ 的符号翻转开关，以及可选的 `Theta` 旋转（八极坐标系相对狭缝的转角，默认 0）。
