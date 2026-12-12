# Kindle 看板 · 云端出图

这个仓库让 GitHub 每小时自动生成一张看板图（天气、金句、德语每日一词、月相、新闻），
发布到一个固定网址。你的 Kindle 会定时去下载这张图显示。**你的电脑不用一直开着。**

`preview-sample.png` 是效果预览。

---

## 在 GitHub 上一步步建好（约 10 分钟）

### 1. 新建仓库
- 登录 github.com（没有账号就先注册，免费）。
- 右上角 **+ → New repository**。
- 名字填 `kindle-dashboard`，选 **Public**（免费账号只有公开仓库能用 Pages）。
- 点 **Create repository**。

### 2. 上传文件
- 在空仓库页面点 **uploading an existing file**（上传现有文件）。
- 把这个文件夹里的东西**全部拖进去**——注意 `.github` 这个隐藏文件夹也要一起传。
  （如果拖拽传不了隐藏文件夹，告诉我，我教你另一种方式。）
- 下面点 **Commit changes**。

### 3. 打开 Pages
- 进仓库的 **Settings（设置）→ 左侧 Pages**。
- **Source** 选 **GitHub Actions**。

### 4. 跑一次出图
- 进 **Actions** 标签页。如果提示要启用 workflow，点 **I understand... enable**。
- 左边选 **Render Kindle dashboard**，右边点 **Run workflow → Run workflow**。
- 等一两分钟变绿勾。

### 5. 拿到你的图片网址
- 浏览器打开（把"你的用户名"换成你的 GitHub 用户名）：
  `https://你的用户名.github.io/kindle-dashboard/dashboard.png`
- 能看到看板图片，就成功了。**把这个网址发给我**，我填进 Kindle 脚本。

---

## 以后怎么改
- **改城市**：在 Actions 里给 workflow 加环境变量，或告诉我帮你改。
- **加金句 / 单词**：编辑 `generator/data/` 下的 JSON。
- **改版式**：编辑 `generator/template.html`。
- 改完提交到 GitHub，下一个整点自动生效（或在 Actions 里手动 Run 一次）。

## 注意
- 仓库连续 60 天没动静，GitHub 会暂停定时任务，收到邮件去 Actions 点一下重新启用即可。
- 免费账号用公开仓库，所以这张图是公开可见的（里面没有你的名字等隐私）。
