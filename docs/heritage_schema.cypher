// ============================================================
// 世界遗产时空图谱智能体 —— Neo4j 图谱定义与演示查询
// 数据库：neo4j（本机 bolt://127.0.0.1:7687）
// 说明：不删除旧医疗节点；以下约束与查询只针对世界遗产标签。
// ============================================================

// ---------- 一、唯一约束（由 scripts/import_heritage.py 自动创建） ----------
CREATE CONSTRAINT heritage_id_unique IF NOT EXISTS
FOR (h:Heritage) REQUIRE h.id IS UNIQUE;

CREATE CONSTRAINT country_iso_unique IF NOT EXISTS
FOR (c:Country) REQUIRE c.iso IS UNIQUE;

CREATE CONSTRAINT region_name_unique IF NOT EXISTS
FOR (r:Region) REQUIRE r.name IS UNIQUE;

CREATE CONSTRAINT category_code_unique IF NOT EXISTS
FOR (c:Category) REQUIRE c.code IS UNIQUE;

CREATE CONSTRAINT criterion_code_unique IF NOT EXISTS
FOR (k:Criterion) REQUIRE k.code IS UNIQUE;

// ---------- 二、图谱结构 ----------
// (:Heritage)-[:LOCATED_IN]->(:Country)        遗产所在国家（跨国遗产连多个国家）
// (:Heritage)-[:IN_REGION]->(:Region)         遗产所在 UNESCO 地区
// (:Heritage)-[:HAS_CATEGORY]->(:Category)    遗产类别
// (:Heritage)-[:MEETS_CRITERION]->(:Criterion) 入选标准 (i)~(x)
//
// Heritage 主要属性：
//   id, name_zh, name_en, display_name, aliases, year_inscribed,
//   category_code, category_zh, region, region_zh, countries_text,
//   states_names, iso_codes, is_transnational, lat, lng, geo_point,
//   point_count, criteria_txt, danger, area_hectares,
//   description_en, description_zh, source_url
// 注意：旧医疗图谱已有 55 个只有 name 的 Category 节点。
//       统计世界遗产类别必须用 HAS_CATEGORY 或 c.code IS NOT NULL。

// ---------- 三、数据规模核对 ----------
MATCH (h:Heritage) RETURN count(h) AS heritage_count;                  // 期望 1273
MATCH (c:Country) WHERE c.iso IS NOT NULL RETURN count(c) AS country_count; // 期望 173
MATCH (r:Region) RETURN count(r) AS region_count;                      // 期望 5
MATCH (c:Category) WHERE c.code IS NOT NULL RETURN count(c) AS category_count; // 期望 3
MATCH (k:Criterion) RETURN count(k) AS criterion_count;                // 期望 9

// ---------- 四、演示查询（至少 5 条，已在 Stage 1 实际运行核对） ----------

// 1) 类别分布：文化遗产 991 / 自然遗产 240 / 双重遗产 42
MATCH (h:Heritage)-[:HAS_CATEGORY]->(c:Category)
RETURN c.code AS code, c.name_zh AS name_zh, count(h) AS value
ORDER BY value DESC;

// 2) 地区分布：欧洲和北美 588 / 亚洲和太平洋 313 / 拉丁美洲和加勒比 155 / 非洲 115 / 阿拉伯地区 102
MATCH (h:Heritage)-[:IN_REGION]->(r:Region)
RETURN r.name AS region, r.name_zh AS region_zh, count(h) AS value
ORDER BY value DESC;

// 3) 国家排行（跨国遗产在每个国家各计一次）
MATCH (h:Heritage)-[:LOCATED_IN]->(c:Country)
RETURN c.iso AS iso, c.name_zh AS name_zh, count(h) AS value
ORDER BY value DESC, iso ASC
LIMIT 10;

// 4) 年度列入数量（时间轴数据；年份是“列入名录年”，不是建造年）
MATCH (h:Heritage)
RETURN h.year_inscribed AS year, count(h) AS value
ORDER BY year;

// 5) 按名称查找：支持中文名、英文名和人工补充别名
//    示例：查“丝绸之路：长安—天山廊道”应命中 id=1442
MATCH (h:Heritage)
WHERE toLower(coalesce(h.name_zh, '')) CONTAINS toLower($keyword)
   OR toLower(h.name_en) CONTAINS toLower($keyword)
   OR any(a IN coalesce(h.aliases, []) WHERE toLower(a) CONTAINS toLower($keyword))
RETURN h.id AS id, h.display_name AS display_name, h.name_en AS name_en,
       h.year_inscribed AS year, h.category_code AS category
ORDER BY h.year_inscribed, h.id
LIMIT 20;

// 6) 单条遗产详情：长城
MATCH (h:Heritage {id: '438'})
OPTIONAL MATCH (h)-[:HAS_CATEGORY]->(cat:Category)
OPTIONAL MATCH (h)-[:LOCATED_IN]->(co:Country)
OPTIONAL MATCH (h)-[:IN_REGION]->(r:Region)
OPTIONAL MATCH (h)-[:MEETS_CRITERION]->(k:Criterion)
RETURN h.id AS id, h.name_zh AS name_zh, h.name_en AS name_en,
       h.year_inscribed AS year, cat.code AS category,
       collect(DISTINCT co.name_zh) AS countries,
       r.name_zh AS region,
       collect(DISTINCT k.code) AS criteria,
       h.lat AS lat, h.lng AS lng, h.source_url AS source_url;

// 7) 国家 + 类别 + 年份范围筛选：中国自然遗产
MATCH (h:Heritage)-[:LOCATED_IN]->(:Country {iso: 'CN'})
MATCH (h)-[:HAS_CATEGORY]->(:Category {code: 'Natural'})
WHERE h.year_inscribed >= 1978 AND h.year_inscribed <= 2026
RETURN h.id AS id, h.display_name AS display_name, h.year_inscribed AS year
ORDER BY year, id;

// 8) 跨国遗产及涉及国家：丝绸之路：长安—天山廊道
MATCH (h:Heritage {id: '1442'})-[:LOCATED_IN]->(c:Country)
RETURN h.display_name AS display_name, h.year_inscribed AS year, h.aliases AS aliases,
       collect(DISTINCT c.iso) AS iso_codes,
       collect(DISTINCT c.name_zh) AS countries;

// 9) 缺经纬度的遗产（不进入地图，但文本仍可回答）
MATCH (h:Heritage)
WHERE h.lat IS NULL OR h.lng IS NULL
RETURN h.id AS id, h.name_en AS name_en;   // 期望 2 条：1567、868

// 10) 按时段累计（截至 1999 年共有多少处）
MATCH (h:Heritage)
WHERE h.year_inscribed <= 1999
RETURN count(h) AS total_until_1999;

// 11) 附近遗产（可选增强，按代表点球面距离，单位米）
MATCH (origin:Heritage {id: '668'})
MATCH (h:Heritage)
WHERE h.id <> origin.id AND h.geo_point IS NOT NULL
WITH h, point.distance(origin.geo_point, h.geo_point) AS meters
ORDER BY meters
LIMIT 5
RETURN h.id AS id, h.display_name AS display_name,
       h.year_inscribed AS year, round(meters) AS meters;

// 12) 数据质量抽查：缺中文名、缺标准、缺国家关系
MATCH (h:Heritage) WHERE h.name_zh IS NULL RETURN count(h) AS missing_name_zh;   // 169
MATCH (h:Heritage) WHERE NOT (h)-[:MEETS_CRITERION]->(:Criterion) RETURN count(h) AS missing_criteria; // 17
MATCH (h:Heritage) WHERE NOT (h)-[:LOCATED_IN]->(:Country) RETURN count(h) AS no_country; // 1（id=148）
