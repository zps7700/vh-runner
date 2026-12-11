# 搬到 Oracle 永久免费机（关机也不停）

目标：**不花钱、7×24 跑、和本机一样的三个进程**。

---

## 0. 先确认仓库能克隆

仓库是私有的，需要 GitHub token（Classic PAT，勾 `repo` 就够，别给 workflow）。
拿到后先在本机试一下（能成功再往下走）：

```bash
git clone --depth 1 https://x-access-token:你的TOKEN@github.com/zps7700/vh-farm.git /tmp/vhtest
```

---

## 1. 注册 Oracle Cloud（15 分钟）

1. 打开 <https://www.oracle.com/cloud/free/>，点 **Start for free**
2. 国家选中国，邮箱用常用邮箱，**Home Region 选 Japan East (Tokyo)** 或 **Singapore**（离得近、免费 ARM 库存多）
3. 绑卡验证身份（**不会扣钱**，只要不点 Upgrade to Pay As You Go）
4. 等邮件开通（一般几分钟，偶尔要人工审核几小时）

---

## 2. 创建实例（关键参数别选错）

Compute → Instances → **Create instance**：

| 项目 | 选什么 |
|---|---|
| Image | **Ubuntu 24.04**（不要选 Oracle Linux） |
| Shape | **VM.Standard.A1.Flex**（ARM，永久免费） |
| OCPU / 内存 | **4 OCPU / 24 GB**（免费额度上限） |
| Boot volume | 100 GB 以内都免费 |
| SSH key | 上传你的公钥，或让它生成并**下载私钥** |
| Networking | 默认 VCN 即可，**不用开放任何入站端口**（只出不进） |

> 如果提示 "Out of host capacity"，换个 Availability Domain，或过几分钟再试（东京/新加坡最容易满）。

---

## 3. 一步到位：初始化脚本

创建页面最下面点 **Show advanced options** → 勾 **Initialization script** → 把 `deploy/cloud-init.yaml` 全文粘进去，把里面的 `__GH_TOKEN__` 换成你的 token。

开机 2~3 分钟后，脚本会自动：装 git/python → 克隆仓库到 `/opt/vh/app` → 建 systemd 服务 → 启动三个进程。

不想在创建页粘贴，也可以等实例起来后 SSH 进去跑：

```bash
ssh -i 你的私钥 ubuntu@实例公网IP
sudo GH_TOKEN=ghp_xxx bash -c "$(curl -fsSL https://raw.githubusercontent.com/zps7700/vh-farm/main/deploy/oracle_setup.sh)"
```

---

## 4. 验证

```bash
systemctl status vhfarm --no-pager
tail -f /opt/vh/farm.log
```

看到 `start traffic / grow / engage` 就是起来了。之后**你电脑关机也不影响**。

想停：

```bash
sudo systemctl stop vhfarm
sudo touch /opt/vh/app/STOP        # 让循环自己收工
sudo systemctl restart vhfarm       # 想恢复时删掉 STOP 再起
```

---

## 5. 换量 / 改配置

改仓库里的 `config.json`（`daily.views/plays/reviews/likes`、`hours_weight` 等），然后在机器上：

```bash
cd /opt/vh/app && sudo git pull && sudo systemctl restart vhfarm
```

---

## 常见坑

- **ARM 没货**：换 AD 或换区域（Tokyo / Osaka / Singapore / Frankfurt 轮着试）
- **pip 报 externally-managed-environment**：脚本里已用 `--break-system-packages`，手动装就加这个参数
- **git clone 401**：token 过期或没勾 repo 权限
- **想改成和本机一样的量**：本机 `config.json` 就是当前生效值，直接沿用
