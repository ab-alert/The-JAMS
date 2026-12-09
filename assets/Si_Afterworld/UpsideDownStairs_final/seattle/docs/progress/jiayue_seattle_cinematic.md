# Seattle Cinematic — 废墟西雅图

NVIDIA Omniverse USD Composer 城市崩塌工程，包含第一人称逃生、第三人称人物跑动、地面开裂和楼体坠入深渊的混合镜头。

## 打开工程

用 GitHub Desktop 克隆仓库并下载 Git LFS 文件，然后在 Composer 中打开根目录的 **`Seattle_Cinematic.usda`**。

- 主相机：`/SeattleRuins/ThirdPerson/Cameras/MixedCut`
- 时间轴：0–384帧，24fps，共16秒；视频输出帧为0–383。
- 个人编辑图层：`layers/firstworld_jiayue.usda`。在 Layer 面板设置为 Authoring Layer 后再修改。
- `Seattle_Cinematic.usda` 只组合图层；原有角色、材质、相机和烘焙动画路径保持不变。

## 文件结构

```text
Seattle_Cinematic.usda                       主场景，只组合图层
layers/
  firstworld_jiayue.usda            jiayuere 的个人编辑图层
assets/seattle/                 完整、可移植的原始USD工程与素材
data/reports/                   动画、物理和依赖检查报告
scripts/                        协作启动和检查工具
docs/jiayue/COLLABORATION.md     协作步骤
assets/seattle/renders/Seattle_Escape_Mixed_16s.mp4  16秒混合镜头视频
assets/seattle/renders/Seattle_ThirdPerson_Collapse_12s.mp4  12秒第三人称片段
```

## 当前成员

| Git标识 | 编辑图层 | 职责 |
|---|---|---|
| jiayuere | `layers/firstworld_jiayue.usda` | 城市场景与镜头维护 |

小组仓库：[ab-alert/The-JAMS](https://github.com/ab-alert/The-JAMS)。本贡献属于 Jiayue 的 First World。其他成员图层及共享主场景由小组按现有职责集成。

## 动画与素材

人物采用骨骼IK关键帧跑动；近景地裂、震动和运镜为USD动画；楼体及碎块沿用PhysX模拟后烘焙的轨迹。播放工程无需重新求解物理。

原始Python脚本随完整源工程保留在 `assets/seattle/`，以保留脚本与场景的同级目录关系。原始启动器中的应用安装路径针对制作电脑；换电脑时直接从 Composer 打开 `Seattle_Cinematic.usda`，或使用 `scripts/open_project.py --kit <kit.exe> --app <composer.kit>`。

Git LFS 管理模型、烘焙动画、纹理、烟雾及视频；主场景和个人编辑层保持文本。最初的交付源ZIP留在本机并被Git忽略，避免重复上传同一份工程。

协作步骤见 [COLLABORATION.md](../jiayue/COLLABORATION.md)，素材来源和许可见 [THIRD_PARTY_NOTICES.md](../jiayue/THIRD_PARTY_NOTICES.md)。

参考：[ASU IXD 协作教程](https://github.com/ASU-IXD/ixd/blob/main/collaborating-with-github.md)。

## 小组集成

`Seattle_Cinematic.usda` 是本次贡献的独立预览入口。`layers/firstworld_jiayue.usda` 是可供小组主场景添加的图层。本提交不新建或修改共享 `main.usda`，也不修改其他成员的内容。
