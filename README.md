# 浮词 FloatLex

Windows 10/11 x64 的轻量悬浮英文词典与翻译工具。窗口贴边自动隐藏，支持全局热键、英汉双解、整句翻译、截图 OCR 翻译和生词本。

![FloatLex 界面预览](assets/preview.png)

## 下载

- **[Windows 便携版 ZIP](https://github.com/903039231/FloatLex/releases/latest/download/FloatLex-Windows-x64-v1.1.1.zip)**
- **[独立 EXE 直接下载](https://github.com/903039231/FloatLex/releases/latest/download/FloatLex.exe)**

解压后双击 `FloatLex.exe`，无需安装。首次运行如遇 SmartScreen，请选择“更多信息 → 仍要运行”。

## 功能

- 单词音标、英美发音、中英双解、例句和联想搜索
- 英文整句翻译，中文自动翻译为英文
- 截图框选文字，本地 OCR 识别后自动翻译；默认快捷键 `Ctrl + Alt + S`
- 左右贴边自动隐藏，悬停快速展开；默认热键 `Ctrl + Alt + Space`
- 生词本、查询历史、剪贴板查询、系统托盘和开机启动
- 数据仅保存在本机 `%APPDATA%\FloatLex\state.json`

## 使用

输入单词、短语或整句后按 `Enter` 查询。点击搜索框右侧扫描按钮、托盘菜单或按 `Ctrl + Alt + S` 可框选屏幕文字并翻译。

鼠标移开窗口会自动收起，移动到屏幕边缘的蓝色把手即可展开。`Esc` 清空输入，再按一次收起窗口。

右键托盘图标可查询剪贴板、固定窗口、设置开机启动或退出。

## 从源码运行

需要 Python 3.12：

```powershell
python -m pip install -r requirements.txt
python main.py
```

构建单文件 EXE：

```powershell
.\build.ps1
```

## 说明

- 截图文字识别完全在本机离线完成；仅识别后的文字会发送给在线翻译服务。
- 在线词典与翻译使用公开接口，需要联网；接口可能限流或调整。
- 程序未做商业代码签名，Windows 可能提示“未知发布者”。
- 本项目与有道、百度、Google 无隶属关系，也未附带任何 API Key。
