# 太阳效果与数据场景

新场景：`Seattle_Dataset_Sun.usda`。它通过相对 sublayer 引用现有的 `Seattle_Dataset_Detail_Preview.usda`，保留原有工程和 USGS 数据响应。

- 太阳高度约 2.06°，从画面左上方照入；独立 DistantLight 产生暖色斜光和阴影。
- 可见太阳是带发光材质的真实球体，关闭投影，避免遮挡太阳平行光。
- 降低原阴天空光强度，增加少量暖色反射补光；原来的太阳灯由新层覆盖为零，避免重复照明。
- 启动脚本启用轻微 FFT Bloom；设置为临时会话，不改变 Composer 全局偏好。
- 新相机 `/SeattleQuake/Cameras/DatasetSun` 使用 24.5 mm 焦距，保留前景设备并露出地平线。

双击根目录 `Open_Seattle_Sun.cmd`，或在 Composer 中直接打开 `Seattle_Dataset_Sun.usda` 并选择上述相机。启动器使用 `COMPOSER_ROOT` 环境变量，未设置时使用本机 `kit-app-template/_build/windows-x86_64/release`。

此版本是离线屋顶与废墟细节镜头，隐藏在线 Google 3D Tiles，因此不依赖 Cesium ion 令牌。完整在线城市另有 Cesium 源场景，需要使用你本人的正常授权。不要将账号令牌写进共享文件。

数据来源、变量与映射见 `USGS_DATASET_BEHAVIORS.md` 及 `data/usgs_dataset_mapping.json`。设备摆动、报警和扬尘由真实记录的加速度驱动；太阳属于美术灯光设计，楼体坠落保留原有动画。该作品是艺术模拟，不是工程结构破坏预测。

视频帧区间 96–431，共 336 帧，24 fps，14 秒。太阳版本直接渲染 1920×1080。
