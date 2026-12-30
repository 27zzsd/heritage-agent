// 批量导入示例：明显虚构的演示数据，不对应任何真实 UNESCO 世界遗产。
export const DEMO_IMPORT_ITEMS = [
  {
    id: '990001',
    name_zh: '【虚构】斗气大陆·乌坦城',
    name_en: 'Utan City · Dou Qi Continent',
    year_inscribed: 2025,
    category_code: 'Cultural',
    region: 'Asia and the Pacific',
    countries: ['CN'],
    criteria_codes: ['ii', 'iii'],
    aliases: ['乌坦城', '斗破苍穹·乌坦城'],
    lat: 30.2741,
    lng: 120.1551,
    danger: false,
    area_hectares: 128.5,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自天蚕土豆《斗破苍穹》的虚构城市，仅用于演示管理员新增、修改、删除功能。',
    source_url: null
  },
  {
    id: '990002',
    name_zh: '【虚构】斗罗大陆·史莱克学院',
    name_en: 'Shrek Academy · Douluo Continent',
    year_inscribed: 2024,
    category_code: 'Mixed',
    region: 'Asia and the Pacific',
    countries: ['CN'],
    criteria_codes: ['iii', 'vii'],
    aliases: ['史莱克学院', '史莱克城', '斗罗大陆·史莱克城'],
    lat: 30.5728,
    lng: 104.0668,
    danger: false,
    area_hectares: 256,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自唐家三少《斗罗大陆》的虚构学院，用于演示修改类别、入选标准和年份。',
    source_url: null
  },
  {
    id: '990003',
    name_zh: '【虚构】遮天·荒古禁地',
    name_en: 'Ancient Forbidden Zone · Zhe Tian',
    year_inscribed: 2023,
    category_code: 'Natural',
    region: 'Asia and the Pacific',
    countries: ['CN'],
    criteria_codes: ['vii', 'viii', 'ix'],
    aliases: ['荒古禁地', '遮天·禁地'],
    lat: 29.652,
    lng: 91.1721,
    danger: false,
    area_hectares: 5120,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自辰东《遮天》的虚构禁地，用于演示自然遗产类别和多条入选标准。',
    source_url: null
  },
  {
    id: '990004',
    name_zh: '【虚构】三体·红岸基地',
    name_en: 'Red Coast Base · The Three-Body Problem',
    year_inscribed: 2022,
    category_code: 'Cultural',
    region: 'Asia and the Pacific',
    countries: ['CN'],
    criteria_codes: ['i', 'iv'],
    aliases: ['红岸基地', '三体·红岸'],
    lat: 45.8038,
    lng: 126.5349,
    danger: false,
    area_hectares: 36.8,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自刘慈欣《三体》的虚构基地，用于演示按名称和编号搜索、编辑简介。',
    source_url: null
  },
  {
    id: '990005',
    name_zh: '【虚构】沙丘·厄拉科斯',
    name_en: 'Arrakis · Dune',
    year_inscribed: 2021,
    category_code: 'Natural',
    region: 'Europe and North America',
    countries: ['US'],
    criteria_codes: ['vii', 'x'],
    aliases: ['厄拉科斯', 'Arrakis', '沙丘星球'],
    lat: 35,
    lng: -110,
    danger: false,
    area_hectares: 150000,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自弗兰克·赫伯特《沙丘》的虚构星球，用于演示按国家、地区筛选和删除。',
    source_url: null
  },
  {
    id: '990006',
    name_zh: '【虚构】基地·川陀',
    name_en: 'Trantor · Foundation',
    year_inscribed: 2020,
    category_code: 'Cultural',
    region: 'Europe and North America',
    countries: ['US'],
    criteria_codes: ['i', 'ii', 'iv'],
    aliases: ['川陀', 'Trantor', '基地·川陀星'],
    lat: 37.7749,
    lng: -122.4194,
    danger: false,
    area_hectares: 2048,
    description_zh:
      '【虚构演示数据，非真实世界遗产】出自艾萨克·阿西莫夫《基地》的虚构星球，用于演示管理员编辑与删除。',
    source_url: null
  }
]
