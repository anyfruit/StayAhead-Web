# Policy Intel Scraper Pack（给国内朋友跑的离线抓取包）

这个 zip 目标：
- 在 **中国大陆/香港** 的网络环境里批量打开链接，抓正文/附件
- 输出一个 **SQLite 数据库 + 快照文件夹**
- 点点把 `data/` 整个拷回主项目目录即可用于站内阅读/检索/LLM 分析

> 注意：本包只抓 **公开网页**。不要用于绕过付费墙/登录限制/敏感系统。

---

## 0. 环境要求（mac 从零也能搞定）
- macOS
- 能上网（关键：在国内跑才能打开那些海外容易被 block 的站）

如果机器上没有 Python：按下面步骤装。

---

## 1) 安装 Homebrew（若已装跳过）
打开 Terminal，执行：
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
装完后按终端提示把 brew 加到 PATH。

验证：
```bash
brew --version
```

---

## 2) 安装 Python 3（若已有跳过）
```bash
brew install python
python3 --version
pip3 --version
```

---

## 3) 解压 zip 并进入目录
例如把 zip 放到桌面：
```bash
cd ~/Desktop
unzip policy-intel-scraper-pack.zip
cd policy-intel-scraper-pack
```

---

## 4) 创建虚拟环境 + 安装依赖（先用最稳版本）
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
```

> `requirements.txt` 是“最小最稳依赖”，基本不会翻车。

可选（想要更好的正文抽取，再装增强包）：
```bash
pip install -r requirements.full.txt
```
如果增强包安装失败也没关系，脚本仍能跑，只是正文抽取没那么准。

---

## 5) 准备 seeds.txt（每行一个 URL）
新建文件：
```bash
touch seeds.txt
open -e seeds.txt
```
把要抓的链接一行一个贴进去保存。

---

## 6) 先做小规模试跑（强烈建议）
```bash
python scraper.py --seeds seeds.txt --out data --max 5 --timeout 30 --sleep 1.0
```
看到 `OK ... -> data/snapshots/<id>.txt` 就说明跑通了。

---

## 7) 全量跑
```bash
python scraper.py --seeds seeds.txt --out data --timeout 30 --sleep 0.5
```

---

## 8) 跑完交付给点点什么
把整个 `data/` 文件夹打包发给点点：
```bash
cd data
zip -r data.zip .
```
发 `data.zip` 即可。

输出说明：
- `data/content.sqlite`（数据库）
- `data/snapshots/`（快照文件：html/txt/pdf）

---

## 常见问题
### Q1: 报错提示缺少编译工具？
先装：
```bash
xcode-select --install
```

### Q2: 某些 URL 抓不到/403/超时？
- 先确认在国内网络下用浏览器能打开
- 增大 timeout：`--timeout 60`
- 降低频率：`--sleep 2.0`

---

## 需要回传给点点的信息（方便迭代）
- `data/content.sqlite`
- 失败的 URL 列表（终端里 FAIL/HTTPxxx 的行）
