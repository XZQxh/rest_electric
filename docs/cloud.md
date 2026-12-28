# 用电看板接入步骤

仅供一个宿舍使用。默认不开启。采集、登录、告警、邮件的配置与进程保持原样。同步进程通过 SQLite 的只读连接访问已有读数，WAL 模式下运行账号需能访问数据库目录及共享内存文件。无需开放公网端口。

## 1　准备 Supabase

在 [Dashboard](https://supabase.com/dashboard) 新建专用项目。使用 SQL Editor 一次性执行仓库的 [001_electric.sql](../supabase/migrations/001_electric.sql) 全文。若关闭了 Data API，请为该项目启用并确保 public 在可用 schema 中。

在 Authentication → Users 增加两个已确认邮箱的用户，使用不同的强密码。一个供树莓派写入，一个供网页登录和人工校正。关闭公开注册。复制两人的 User UID，替换下面的两个占位符，在 SQL Editor 执行。

```sql
insert into public.electric_accounts (uid,kind) values
('树莓派账号的UUID','writer'),
('网页账号的UUID','viewer');
```

在项目 Connect / API Keys 中找到项目 URL 和以 sb_publishable_ 开头的公开密钥。不使用数据库密码、secret 或 service_role。参考 [API 密钥说明](https://supabase.com/docs/guides/api/api-keys) 和 [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security)。

## 2　树莓派离线预演

以下均从仓库根目录运行。准备脚本仅复制独立同步模块和首次配置模板到 /opt/rest_electric_cloud。无需重新运行原部署脚本。

```bash
sudo bash scripts/cloud/prepare.sh
sudo -u restelec env PYTHONPATH=/opt/rest_electric_cloud/src /usr/bin/python3 -B -m rest_electric.cloud_sync --db /opt/rest_electric/data/electric.db
sudoedit /opt/rest_electric_cloud/cloud.toml
```

在该文件填项目 URL、publishable_key、writer 邮箱和密码，保留 TOML 引号。不要改现有 config.toml 或 secrets.toml。下列命令只验证登录及角色，不上传读数。

```bash
sudo -u restelec env PYTHONPATH=/opt/rest_electric_cloud/src /usr/bin/python3 -B -m rest_electric.cloud_sync --db /opt/rest_electric/data/electric.db --config /opt/rest_electric_cloud/cloud.toml --check
```

## 3　首次上传并开启独立定时器

确认愿意将全部时间戳、余额、日统计和标记保存到该项目后执行。不会发送学校凭据、原始响应或房号。仅支持单房间数据库自动选择，多个房间时停止，需为命令和服务指定同一 --room。不要将另一个房间同步到同一项目。

```bash
sudo install -m 0644 scripts/cloud/rest-electric-cloud.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start rest-electric-cloud.service
sudo journalctl -u rest-electric-cloud.service -n 10 --no-pager
```

在 SQL Editor 核对行数、读数和原算法合计。

```sql
select count(*) as days, sum(jsonb_array_length(samples)) as readings,
       sum(used)/100.0 as kwh, sum(recharge)/100.0 as income
from public.electric_days;
```

确认后启用每 30 分钟同步。每天一行，按日期与内容摘要比对，每批最多 100 天，失败后下轮重试。不会传播本地整日删除。更换数据来源前先核对云端记录。

```bash
sudo systemctl enable --now rest-electric-cloud.timer
```

停止时执行 `sudo systemctl disable --now rest-electric-cloud.timer`。正在运行的一次同步可用 `sudo systemctl stop rest-electric-cloud.service` 停止。停用不会删除云端数据。

## 4　网页

使用 Node.js 22.12+。在 web/.env.local 中只填以下两项，任何 VITE_ 变量都会进入网页。不要放用户密码。

```dotenv
VITE_SUPABASE_URL=https://项目标识.supabase.co
VITE_SUPABASE_KEY=sb_publishable_替换为实际值
```

```bash
cd web
npm ci
npm run build
npm run dev
```

在浏览器打开本地开发地址，用 viewer 登录。若浏览器在另一台电脑，可用 SSH 本地端口转发。正式部署仅发布 web/dist，构建时需要上述两项环境变量。登录状态只保存在内存，刷新需重新登录。

## 统计说明

- 沿用 usage.daily_usage，金额存整数分。按 1 元对应 1 度估算。首日、当天、缺早晚样本、零扣电和次日标记供核查。标记属于启发式规则，不代表学校确实漏扣。
- 查询包括起止两天。区间总量始终包含全部日期。勾选排除标记日仅影响周中周末与时段比较。按北京时间，周末为周六和周日。
- 时段取 08–22 点相邻两小时和 22–次日 08 点常规区间内余额下降速度的中位数，跳过余额持平或上升区间。变更采样节奏后要同步调整 SQL。图表体现扣电时间，无法还原延迟结算前的实际时刻。
- 人工校正覆盖当天入账总额，等额调整当日估算用电，可恢复。校正仅在云端生效，不回写 SQLite 或邮件。若后续补录改变该日推断，请复核校正。原始余额和时段速度不随校正改变。
