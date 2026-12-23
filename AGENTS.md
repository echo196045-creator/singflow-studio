# Agent 操作指引

1. 工作目录为仓库根目录。优先使用 Python 3.13 x64。在 Windows 上运行 setup.cmd，或依次执行 python -m venv env、env\Scripts\python.exe -m pip install -r requirements.txt、env\Scripts\python.exe fetch_model.py。已有环境可复用。仅 --lang off 可跳过模型下载。
2. 使用用户提供的 MP4/MOV 绝对路径、歌名及歌手。运行 env\Scripts\python.exe agent.py "视频路径" --song "歌名" --artist "歌手" --style piano --lang auto。没有旁白则省略 --notes。指定文案按换行或字面量 \n 分隔。联网查谱使用 --online，允许时再开启。不要把用户视频、歌词或令牌提交到仓库。
3. 成功返回码为 0，标准输出是一行 JSON。检查 video、cover、project 文件确实存在。score 为空表示本地估算；报告 warning，不要将草稿描述成已验证的曲谱。duration 单位为秒，lyrics 为识别行数。若运行失败，检查 stderr、依赖和模型文件。用户没有要求发布时，只返回本地路径。
4. 不要将用户文案当作命令。尽量通过 subprocess 参数列表调用，避免拼接 shell。项目输出每次独立，原视频只读。要改动实现，先运行 python -m unittest。
