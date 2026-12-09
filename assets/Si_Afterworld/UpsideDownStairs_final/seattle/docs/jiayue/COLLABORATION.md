# 协作流程

参考：[ASU IXD Omniverse + GitHub 协作说明](https://github.com/ASU-IXD/ixd/blob/main/collaborating-with-github.md)。

1. 在 GitHub Desktop 克隆仓库，或把本目录添加为现有本地仓库。按提示初始化 Git LFS。
2. 每次开始前先 Fetch / Pull，再打开 Composer 中的 `Seattle_Cinematic.usda`。
3. 在 Layer 面板将 `layers/firstworld_jiayue.usda` 设置为 Authoring Layer，再编辑场景。
4. 新模型、纹理保存在 `assets/`，CSV 保存在 `data/`，脚本保存在 `scripts/`。USD引用使用相对路径。
5. 保存后在 GitHub Desktop 检查变更，只提交自己的图层和新增素材，Commit 后 Push。
6. 新成员由负责人新建 `layers/[part]_[username].usda`，并加入 `Seattle_Cinematic.usda` 的 subLayers。主场景与共享基线由负责人维护。

当前USD内部使用 `/SeattleRuins` 等既有路径，保留这些路径可以保证物理、骨骼、相机绑定正常。新成员的对象可放在各自独立Xform下。已有对象的修改通过自己的图层覆盖。

`Seattle_Cinematic.usda` 和 `layers/` 以文本存储，便于查看变更；体积大的原始烘焙动画、模型、纹理、烟雾、音视频由 Git LFS 管理。不要直接通过 GitHub 的 Download ZIP 获取协作副本；使用支持 LFS 的 GitHub Desktop 克隆，或在 Git 克隆后运行 `git lfs pull`。

已有共享源资产中的骨骼/相机/动画属于依赖基线，不要由多位成员同时改同一文件。出现冲突时先检查文件归属，不要自动丢弃他人的修改。

小组最终集成时，由负责人把 `layers/firstworld_jiayue.usda` 加入共享 `main.usda`。当前提交只提供自有图层和独立预览入口，不重写小组的主场景。
