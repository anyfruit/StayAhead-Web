#!/usr/bin/env python3
"""
seed_data.py — 写入一批演示数据，方便首次启动即可看到效果
无需网络，直接本地生成。
"""
import sys
from pathlib import Path
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).parent))
from db import init_db, upsert_item

DEMO_ITEMS = [
    {
        "url": "https://www.nea.gov.cn/2024/01/05/c_1310762051.htm",
        "title": "国家能源局关于加强新型储能电站接入电网管理的通知",
        "summary": "为规范新型储能电站接入电网管理，保障电力系统安全稳定运行，促进新型储能健康发展，国家能源局印发通知，要求各地能源主管部门加强对新型储能电站并网调试、验收及运行的全过程管理，明确涉网性能技术要求，强化日常监督检查。",
        "date": (date.today() - timedelta(days=5)).isoformat(),
        "source_id": "nea_news",
        "source_name": "国家能源局",
        "region": "全国",
        "categories": ["政策", "标准"],
        "tags": ["储能", "并网"],
    },
    {
        "url": "https://www.ndrc.gov.cn/xxgk/zcfb/2024/20240210.htm",
        "title": "国家发展改革委关于完善新能源汽车充换电基础设施支持政策的通知",
        "summary": "国家发展改革委、国家能源局联合印发通知，提出完善新能源汽车充换电基础设施支持政策，加大财政补贴力度，降低充换电运营成本，推动充电网络与电网协同发展，探索车网互动（V2G）及储能应用场景。",
        "date": (date.today() - timedelta(days=12)).isoformat(),
        "source_id": "ndrc_zcfb",
        "source_name": "国家发展和改革委员会-政策发布",
        "region": "全国",
        "categories": ["政策", "补贴"],
        "tags": ["储能", "补贴", "电价"],
    },
    {
        "url": "https://www.miit.gov.cn/zwgk/zcjd/20240215_art.htm",
        "title": "工业和信息化部发布锂离子电池行业规范条件（2024年版）",
        "summary": "工业和信息化部发布《锂离子电池行业规范条件（2024年版）》，对锂电池企业在生产条件、产品性能、资源综合利用及环境保护等方面提出更高要求，强化对电化学储能用锂电池的安全性能要求，提升行业整体水平。",
        "date": (date.today() - timedelta(days=18)).isoformat(),
        "source_id": "miit_zggs",
        "source_name": "工业和信息化部-通知公告",
        "region": "全国",
        "categories": ["标准", "合规"],
        "tags": ["锂电", "储能", "强标"],
    },
    {
        "url": "https://www.mof.gov.cn/zhengwuxinxi/zhengcefabu/2024/20240220.htm",
        "title": "财政部关于支持新型储能产业发展的财政政策意见",
        "summary": "财政部发布支持新型储能产业发展财政政策意见，明确对电化学储能、压缩空气储能等新型储能项目给予专项补贴，支持储能关键技术研发，鼓励地方政府配套财政支持政策，推动储能成本下降和规模化应用。",
        "date": (date.today() - timedelta(days=22)).isoformat(),
        "source_id": "mof_zcfb",
        "source_name": "财政部-政策文件",
        "region": "全国",
        "categories": ["补贴", "政策"],
        "tags": ["储能", "补贴"],
    },
    {
        "url": "https://www.samr.gov.cn/xw/zj/2024/20240301.htm",
        "title": "国家市场监管总局发布《电化学储能电站安全规程》强制性国家标准",
        "summary": "国家市场监督管理总局、国家标准化管理委员会联合发布《电化学储能电站安全规程》（GB XXXXX-2024），该强制性标准将于2024年7月1日起正式实施，对储能电站的消防安全、电气安全、运行维护等方面提出强制性要求。",
        "date": (date.today() - timedelta(days=3)).isoformat(),
        "source_id": "samr_news",
        "source_name": "国家市场监督管理总局-新闻",
        "region": "全国",
        "categories": ["标准", "合规"],
        "tags": ["储能", "消防", "强标"],
    },
    {
        "url": "https://drc.gd.gov.cn/zwgk/zcwj/2024/20240305.htm",
        "title": "广东省发展改革委关于印发广东省促进新型储能电站发展若干措施的通知",
        "summary": "广东省发展和改革委员会印发《广东省促进新型储能电站发展若干措施》，提出对新建并网运行的电化学储能电站给予每千瓦时0.3元补贴，支持参与电力辅助服务市场，鼓励在重要工业园区配建储能，同步完善调峰调频市场机制。",
        "date": (date.today() - timedelta(days=8)).isoformat(),
        "source_id": "gdrc_news",
        "source_name": "广东省发展和改革委员会",
        "region": "广东",
        "categories": ["补贴", "政策"],
        "tags": ["储能", "补贴", "电价"],
    },
    {
        "url": "https://fgw.zj.gov.cn/art/2024/3/10/art_1229.html",
        "title": "浙江省发展改革委关于开展2024年度新型储能示范项目申报工作的通知",
        "summary": "浙江省发展改革委组织开展2024年度新型储能示范项目申报，鼓励大容量、长时储能项目申报，重点支持电化学储能、液流电池、压缩空气储能等多种技术路线，通过评审的项目将获得省级专项资金支持。",
        "date": (date.today() - timedelta(days=15)).isoformat(),
        "source_id": "zjfgw_news",
        "source_name": "浙江省发展和改革委员会",
        "region": "浙江",
        "categories": ["补贴", "政策"],
        "tags": ["储能", "补贴"],
    },
    {
        "url": "https://fgw.shandong.gov.cn/art/2024/3/12/art_1234.html",
        "title": "山东省能源局关于印发山东省新型储能参与电力市场交易实施方案的通知",
        "summary": "山东省能源局印发《山东省新型储能参与电力市场交易实施方案》，明确新型储能可作为独立市场主体参与山东电力现货市场、辅助服务市场及容量市场，细化报价、结算及考核规则，打通储能市场化收益渠道。",
        "date": (date.today() - timedelta(days=11)).isoformat(),
        "source_id": "sdfgw_news",
        "source_name": "山东省发展和改革委员会",
        "region": "山东",
        "categories": ["政策"],
        "tags": ["储能", "电价", "并网"],
    },
    {
        "url": "https://deal.ggzy.gov.cn/ds/deal/20240308_001.htm",
        "title": "【招标公告】某市100MW/200MWh电化学储能电站EPC总承包工程招标",
        "summary": "招标人：某省属国有能源集团有限公司。项目概况：在某市建设100MW/200MWh电化学储能电站，采用EPC总承包模式，电池技术路线不限（磷酸铁锂优先），工期要求12个月。投标截止时间：2024年4月15日。",
        "date": (date.today() - timedelta(days=6)).isoformat(),
        "source_id": "ggzy_bid",
        "source_name": "全国公共资源交易平台",
        "region": "全国",
        "categories": ["招标"],
        "tags": ["储能", "锂电", "招标"],
    },
    {
        "url": "https://www.cec.org.cn/detail/2024/0315.html",
        "title": "中国电力企业联合会发布2024年新型储能并网技术要求团体标准",
        "summary": "中国电力企业联合会发布《新型储能并网技术要求》团体标准（T/CEC XXX-2024），对新型储能电站的一次调频、调峰、无功电压控制及涉网保护等功能提出详细技术规范，为储能电站接入电网提供统一技术依据。",
        "date": (date.today() - timedelta(days=9)).isoformat(),
        "source_id": "cec_news",
        "source_name": "中国电力企业联合会",
        "region": "全国",
        "categories": ["标准"],
        "tags": ["储能", "并网", "强标"],
    },
    {
        "url": "https://www.nea.gov.cn/2024/03/18/c_wind_offshore.htm",
        "title": "国家能源局发布2024年海上风电发展规划（征求意见稿）",
        "summary": "国家能源局就《2024年海上风电发展规划》公开征求意见，规划提出十五五期间新增海上风电装机不低于5000万千瓦，鼓励海上风电配套建设共享储能，探索海上风储一体化开发模式，支持深远海浮式风电技术示范。",
        "date": (date.today() - timedelta(days=2)).isoformat(),
        "source_id": "nea_news",
        "source_name": "国家能源局",
        "region": "全国",
        "categories": ["政策"],
        "tags": ["风电", "储能", "并网"],
    },
    {
        "url": "https://nyj.jiangsu.gov.cn/col/col86362/2024_0320.html",
        "title": "江苏省能源局关于2024年光伏发电项目建设管理有关事项的通知",
        "summary": "江苏省能源局通知明确，2024年集中式光伏电站须按装机容量10%配套建设储能设施，储能时长不低于2小时，鼓励采用液流电池等长时储能技术；分布式光伏项目鼓励配储，新增光伏并网容量优先分配给配储项目。",
        "date": (date.today() - timedelta(days=4)).isoformat(),
        "source_id": "jsnyjj_news",
        "source_name": "江苏省能源局",
        "region": "江苏",
        "categories": ["政策", "标准"],
        "tags": ["光伏", "储能", "并网", "补贴"],
    },
]


def main():
    init_db()
    inserted = 0
    for item in DEMO_ITEMS:
        if upsert_item(item):
            inserted += 1
            print(f"  [INSERT] {item['date']} | {item['title'][:50]}")
        else:
            print(f"  [SKIP]   {item['date']} | {item['title'][:50]} (已存在)")
    print(f"\n完成：新增 {inserted}/{len(DEMO_ITEMS)} 条演示数据")


if __name__ == "__main__":
    main()
