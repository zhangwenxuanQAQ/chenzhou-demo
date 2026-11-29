/**
 * 模拟企业用户（普通角色 user）
 * ------------------------------------------------------------------
 * 覆盖《企业数据填报"一件事"用户须知及智能导办》中定义的 8 类经营主体。
 * 登录账号 = 统一社会信用代码 / 注册号；统一演示密码见 DEMO_PASSWORD。
 * 企业数据字段用于年报信息项的自动带入与企业类型适配。
 */

export const DEMO_PASSWORD = '123456'

/** 8 类经营主体（与用户须知 F15–F22 一致） */
export const ENTERPRISE_TYPES = [
  { key: 'private_company',      label: '私营公司',        code: '01', desc: '私营有限责任公司 / 股份有限公司' },
  { key: 'nonprivate_company',   label: '非私营公司',      code: '02', desc: '国有、集体、港澳台商、外商控股公司' },
  { key: 'private_other',        label: '私营其他企业',    code: '03', desc: '个人独资、合伙企业等私营非公司企业' },
  { key: 'nonprivate_other',     label: '非私营其他企业',  code: '04', desc: '国有 / 集体等非公司制企业' },
  { key: 'private_branch',       label: '私营分支机构',    code: '05', desc: '私营企业设立的分公司 / 分支机构' },
  { key: 'nonprivate_branch',    label: '非私营分支机构',  code: '06', desc: '非私营企业设立的分公司 / 分支机构' },
  { key: 'cooperative',          label: '农民专业合作社',  code: '07', desc: '农民专业合作社及其联合社' },
  { key: 'individual',           label: '个体工商户',      code: '08', desc: '个体工商户' },
]

/**
 * 每类企业给出 2 个账号，便于演示"同类型不同企业"的数据带入。
 * unifiedCreditCode 优先级高于 regNo，两者均可用于登录。
 */
export const ENTERPRISE_USERS = [
  // ── 1 私营公司 ──
  {
    username: '91431000MA4L1ABC2K', apiKey: '6lR0oTplnDE8DlUWaW-ouWLyB0FHPQkQ_4xLLAMDo-A', unifiedCreditCode: '91431000MA4L1ABC2K', regNo: '4310001000218',
    password: DEMO_PASSWORD, display_name: '郴州鑫盛电子有限公司', role: 'user',
    companyTypeKey: 'private_company', companyType: '私营公司', companyTypeDetail: '有限责任公司',
    legalPerson: '陈志远', registeredCapital: '500.00万元', businessScope: '电子产品制造；电子元器件销售；技术服务与进出口',
    establishedDate: '2018-06-12', businessPhone: '0735-2886601', businessAddress: '湖南省郴州市北湖区解放路188号',
    postalCode: '423000', email: 'xinsheng@czxsdz.com', phone: '13873520001',
    operatingStatus: '1', holdingType: '3', empNum: 42, femaleEmpNum: 18, mainBusiness: '电子产品制造与销售',
  },
  {
    username: '91431002MA4P8R9T0W', apiKey: 'YLLp3yagF8kCnjO2kQ8Uwr9XHfG-0LmZwwirbgEVBxc', unifiedCreditCode: '91431002MA4P8R9T0W', regNo: '4310021000642',
    password: DEMO_PASSWORD, display_name: '郴州星河科技有限公司', role: 'user',
    companyTypeKey: 'private_company', companyType: '私营公司', companyTypeDetail: '股份有限公司',
    legalPerson: '刘星河', registeredCapital: '1000.00万元', businessScope: '软件开发；信息系统集成；互联网信息服务',
    establishedDate: '2016-09-01', businessPhone: '0735-2156688', businessAddress: '湖南省郴州市苏仙区青年大道88号',
    postalCode: '423000', email: 'lxh@xinghe-tech.cn', phone: '13873520002',
    operatingStatus: '1', holdingType: '3', empNum: 72, femaleEmpNum: 31, mainBusiness: '软件与信息技术服务',
  },

  // ── 2 非私营公司 ──
  {
    username: '91431000MA4K2D3E4F', apiKey: 'lEphI_qSL-rOHFe-2GIqF-kw0Xh3pcn4fyCJYQ96FqI', unifiedCreditCode: '91431000MA4K2D3E4F', regNo: '4310001000376',
    password: DEMO_PASSWORD, display_name: '郴州湘南水务集团有限公司', role: 'user',
    companyTypeKey: 'nonprivate_company', companyType: '非私营公司', companyTypeDetail: '有限责任公司（国有独资）',
    legalPerson: '陈建国', registeredCapital: '20000.00万元', businessScope: '自来水生产与供应；水务工程建设与运营',
    establishedDate: '2003-04-18', businessPhone: '0735-2221100', businessAddress: '湖南省郴州市北湖区人民西路16号',
    postalCode: '423000', email: 'office@xnwater.cn', phone: '13873520003',
    operatingStatus: '1', holdingType: '1', empNum: 356, femaleEmpNum: 142, mainBusiness: '水务供应与工程',
  },
  {
    username: '91431002MA4Y5A6B7C', apiKey: 'WqXgsHCAYOoj93v9vzdvJasKs0mC38plD50I_jWLeEk', unifiedCreditCode: '91431002MA4Y5A6B7C', regNo: '4310021000981',
    password: DEMO_PASSWORD, display_name: '郴州高新发展投资有限公司', role: 'user',
    companyTypeKey: 'nonprivate_company', companyType: '非私营公司', companyTypeDetail: '有限责任公司（国有控股）',
    legalPerson: '周敏', registeredCapital: '50000.00万元', businessScope: '园区投资开发；基础设施建设；资产管理',
    establishedDate: '2012-11-20', businessPhone: '0735-2659000', businessAddress: '湖南省郴州市苏仙区郴州大道229号',
    postalCode: '423000', email: 'gz@cxgxfz.cn', phone: '13873520004',
    operatingStatus: '1', holdingType: '1', empNum: 128, femaleEmpNum: 55, mainBusiness: '园区开发与投资',
  },

  // ── 3 私营其他企业 ──
  {
    username: '91431000MA4M5N6P7Q', apiKey: 'P0nf9nExeITFeC6A_1kdEDcnZtAPqLtiwHKNFH9HN8M', unifiedCreditCode: '91431000MA4M5N6P7Q', regNo: '4310001000493',
    password: DEMO_PASSWORD, display_name: '郴州永信建材经营部（普通合伙）', role: 'user',
    companyTypeKey: 'private_other', companyType: '私营其他企业', companyTypeDetail: '普通合伙企业',
    legalPerson: '何永信', registeredCapital: '300.00万元', businessScope: '建筑材料批发零售；室内外装饰工程设计施工',
    establishedDate: '2017-05-26', businessPhone: '0735-2478899', businessAddress: '湖南省郴州市北湖区五岭大道69号',
    postalCode: '423000', email: 'yxjc@163.com', phone: '13873520005',
    operatingStatus: '1', holdingType: '3', empNum: 19, femaleEmpNum: 7, mainBusiness: '建材批发与装饰施工',
  },
  {
    username: '91431002MA4T7U8V9X', apiKey: '9v6Z-XjRxsm-yKlU-xf2bYZLySzNJwINn0vk47hodQ8', unifiedCreditCode: '91431002MA4T7U8V9X', regNo: '4310021001105',
    password: DEMO_PASSWORD, display_name: '郴州惠民农业开发中心（个人独资）', role: 'user',
    companyTypeKey: 'private_other', companyType: '私营其他企业', companyTypeDetail: '个人独资企业',
    legalPerson: '黄惠民', registeredCapital: '150.00万元', businessScope: '农产品种植与销售；农业技术咨询',
    establishedDate: '2020-03-08', businessPhone: '0735-2981234', businessAddress: '湖南省郴州市苏仙区飞天山镇农业园',
    postalCode: '423000', email: 'hmny@qq.com', phone: '13873520006',
    operatingStatus: '1', holdingType: '3', empNum: 26, femaleEmpNum: 11, mainBusiness: '农产品种植与销售',
  },

  // ── 4 非私营其他企业 ──
  {
    username: '91431000MA4Q1B2C3D', apiKey: '2KwDX8UcXeZzV26WiRaZSwWI-NdePF5L-micQiNzndg', unifiedCreditCode: '91431000MA4Q1B2C3D', regNo: '4310001000558',
    password: DEMO_PASSWORD, display_name: '郴州市供销合作社联合社', role: 'user',
    companyTypeKey: 'nonprivate_other', companyType: '非私营其他企业', companyTypeDetail: '集体企业',
    legalPerson: '李长青', registeredCapital: '800.00万元', businessScope: '农业生产资料供应；日用消费品销售；农村电商服务',
    establishedDate: '1958-08-01', businessPhone: '0735-2882200', businessAddress: '湖南省郴州市北湖区国庆北路12号',
    postalCode: '423000', email: 'czgxs@hunan.cn', phone: '13873520007',
    operatingStatus: '1', holdingType: '2', empNum: 94, femaleEmpNum: 40, mainBusiness: '农资供应与农村商贸',
  },
  {
    username: '91431002MA4W3E4F5G', apiKey: 'C0yPOvEYr0tE8Vc6SwmZFqXkh-IJKrfwVbwoSP6ArFc', unifiedCreditCode: '91431002MA4W3E4F5G', regNo: '4310021001277',
    password: DEMO_PASSWORD, display_name: '郴州北湖城镇集体工业联社', role: 'user',
    companyTypeKey: 'nonprivate_other', companyType: '非私营其他企业', companyTypeDetail: '集体企业',
    legalPerson: '曹建平', registeredCapital: '420.00万元', businessScope: '五金加工；机械配件制造；场地租赁',
    establishedDate: '1985-02-14', businessPhone: '0735-2734567', businessAddress: '湖南省郴州市北湖区工业大道32号',
    postalCode: '423000', email: 'bhjtgy@126.com', phone: '13873520008',
    operatingStatus: '1', holdingType: '2', empNum: 63, femaleEmpNum: 24, mainBusiness: '五金机械加工',
  },

  // ── 5 私营分支机构 ──
  {
    username: '91431003MA4U1W2X3Y', apiKey: 'EDE8funvdpPsXJpDXZ_pNWyr9M0O9ZgZb9VzW7O4FwY', unifiedCreditCode: '91431003MA4U1W2X3Y', regNo: '4310031000134',
    password: DEMO_PASSWORD, display_name: '郴州鑫盛电子有限公司长沙分公司', role: 'user',
    companyTypeKey: 'private_branch', companyType: '私营分支机构', companyTypeDetail: '有限责任公司分公司',
    parentEnterpriseName: '郴州鑫盛电子有限公司', parentUnifiedCreditCode: '91431000MA4L1ABC2K',
    legalPerson: '张三', registeredCapital: '—（分支机构）', businessScope: '电子产品销售；技术服务',
    establishedDate: '2021-07-15', businessPhone: '0731-88889999', businessAddress: '湖南省长沙市岳麓区麓谷大道627号',
    postalCode: '410205', email: 'cs@xinsheng.cn', phone: '13873520009',
    operatingStatus: '1', empNum: 22, femaleEmpNum: 9, mainBusiness: '电子产品销售',
  },
  {
    username: '91431003MA4S5T6U7V', apiKey: 'VSuBQJ59L32dlxPfhJK6W82RLms0W8zQa1JM4kcDuEA', unifiedCreditCode: '91431003MA4S5T6U7V', regNo: '4310031000289',
    password: DEMO_PASSWORD, display_name: '郴州星河科技有限公司深圳分公司', role: 'user',
    companyTypeKey: 'private_branch', companyType: '私营分支机构', companyTypeDetail: '股份有限公司分公司',
    parentEnterpriseName: '郴州星河科技有限公司', parentUnifiedCreditCode: '91431002MA4P8R9T0W',
    legalPerson: '刘星河', registeredCapital: '—（分支机构）', businessScope: '软件开发；信息技术服务',
    establishedDate: '2022-04-02', businessPhone: '0755-26668888', businessAddress: '广东省深圳市南山区科技园南区9栋',
    postalCode: '518000', email: 'sz@xinghe-tech.cn', phone: '13873520010',
    operatingStatus: '1', empNum: 35, femaleEmpNum: 15, mainBusiness: '软件研发服务',
  },

  // ── 6 非私营分支机构 ──
  {
    username: '91431003MA4H1J2K3L', apiKey: 'cdPq2m7Oa_uww_EINH0CCxtZZoAUMsC24UTXrT58QQE', unifiedCreditCode: '91431003MA4H1J2K3L', regNo: '4310031000367',
    password: DEMO_PASSWORD, display_name: '郴州湘南水务集团有限公司资兴分公司', role: 'user',
    companyTypeKey: 'nonprivate_branch', companyType: '非私营分支机构', companyTypeDetail: '国有独资公司分公司',
    parentEnterpriseName: '郴州湘南水务集团有限公司', parentUnifiedCreditCode: '91431000MA4K2D3E4F',
    legalPerson: '陈建国', registeredCapital: '—（分支机构）', businessScope: '自来水供应；管网维护',
    establishedDate: '2010-10-28', businessPhone: '0735-3322110', businessAddress: '湖南省资兴市东江街道康王大道36号',
    postalCode: '423400', email: 'zx@xnwater.cn', phone: '13873520011',
    operatingStatus: '1', empNum: 48, femaleEmpNum: 18, mainBusiness: '自来水供应',
  },
  {
    username: '91431003MA4N4P5Q6R', apiKey: 'tedl6Z5x6_2tBADjzB50QDuB1blueb0RqlZD-Azwmpc', unifiedCreditCode: '91431003MA4N4P5Q6R', regNo: '4310031000442',
    password: DEMO_PASSWORD, display_name: '郴州高新发展投资有限公司郴州分公司', role: 'user',
    companyTypeKey: 'nonprivate_branch', companyType: '非私营分支机构', companyTypeDetail: '国有控股公司分公司',
    parentEnterpriseName: '郴州高新发展投资有限公司', parentUnifiedCreditCode: '91431002MA4Y5A6B7C',
    legalPerson: '周敏', registeredCapital: '—（分支机构）', businessScope: '园区运营；物业管理',
    establishedDate: '2015-06-19', businessPhone: '0735-2659111', businessAddress: '湖南省郴州市苏仙区郴州大道229号',
    postalCode: '423000', email: 'cx@cxgxfz.cn', phone: '13873520012',
    operatingStatus: '1', empNum: 31, femaleEmpNum: 12, mainBusiness: '园区运营与物业',
  },

  // ── 7 农民专业合作社 ──
  {
    username: '93431004MA4L1234X', apiKey: '4IXgkcFp0v3BxUNBjDquGpUcLSrxmIXC9hamQjEroL8', unifiedCreditCode: '93431004MA4L1234X', regNo: '431004NA000012X',
    password: DEMO_PASSWORD, display_name: '郴州苏仙区惠民优质稻种植专业合作社', role: 'user',
    companyTypeKey: 'cooperative', companyType: '农民专业合作社', companyTypeDetail: '农民专业合作社',
    legalPerson: '欧阳建国', registeredCapital: '260.00万元', businessScope: '优质稻种植；稻谷加工销售；农业机械化服务',
    establishedDate: '2014-03-21', businessPhone: '0735-2986688', businessAddress: '湖南省郴州市苏仙区许家洞镇惠民村',
    postalCode: '423000', email: 'hmyd@163.com', phone: '13873520013',
    operatingStatus: '1', empNum: 56, femaleEmpNum: 23, mainBusiness: '优质稻种植与加工',
    memberNum: 128, farmerNum: 119, newMemberNum: 12, exitMemberNum: 3,
  },
  {
    username: '93431004MA4L5678Y', apiKey: 'uwzxzOiZSGvLV6GjlX0ei4fXEZ9ukg4mjzsTL8GiEiQ', unifiedCreditCode: '93431004MA4L5678Y', regNo: '431004NA000028X',
    password: DEMO_PASSWORD, display_name: '郴州汝城高山茶叶种植专业合作社', role: 'user',
    companyTypeKey: 'cooperative', companyType: '农民专业合作社', companyTypeDetail: '农民专业合作社联合社',
    legalPerson: '朱春茶', registeredCapital: '180.00万元', businessScope: '茶叶种植；茶叶加工与销售；茶旅融合服务',
    establishedDate: '2018-09-12', businessPhone: '0735-8221668', businessAddress: '湖南省郴州市汝城县文明瑶族乡高山村',
    postalCode: '424100', email: 'rcgscy@qq.com', phone: '13873520014',
    operatingStatus: '1', empNum: 41, femaleEmpNum: 19, mainBusiness: '高山茶叶种植加工',
    memberNum: 86, farmerNum: 82, newMemberNum: 8, exitMemberNum: 2,
  },

  // ── 8 个体工商户 ──
  {
    username: '92431005MA4L5678Y', apiKey: 'VL18Gms1TbVJWk6Pj9p77R3xTFQaKk8k79e5RpUfUPU', unifiedCreditCode: '92431005MA4L5678Y', regNo: '4310056000341',
    password: DEMO_PASSWORD, display_name: '郴州市北湖区家和餐饮店', role: 'user',
    companyTypeKey: 'individual', companyType: '个体工商户', companyTypeDetail: '个体工商户',
    legalPerson: '王五', registeredCapital: '30.00万元', businessScope: '热食类食品制售；预包装食品销售',
    establishedDate: '2021-10-08', businessPhone: '13873520015', businessAddress: '湖南省郴州市北湖区人民路36号',
    postalCode: '423000', email: 'jiashi@163.com', phone: '13873520015',
    operatingStatus: '1', empNum: 8, femaleEmpNum: 4, mainBusiness: '餐饮堂食与外卖',
  },
  {
    username: '92431005MA4L9012Z', apiKey: 'hjvoXxz7GMsqhsZxZdnzFjoTHL2hOzwm8anIWfwELkQ', unifiedCreditCode: '92431005MA4L9012Z', regNo: '4310056000518',
    password: DEMO_PASSWORD, display_name: '郴州市苏仙区志远五金店', role: 'user',
    companyTypeKey: 'individual', companyType: '个体工商户', companyTypeDetail: '个体工商户',
    legalPerson: '赵志远', registeredCapital: '12.00万元', businessScope: '五金工具零售；水电安装服务',
    establishedDate: '2019-07-23', businessPhone: '13873520016', businessAddress: '湖南省郴州市苏仙区香雪路121号',
    postalCode: '423000', email: 'zywj@qq.com', phone: '13873520016',
    operatingStatus: '1', empNum: 5, femaleEmpNum: 1, mainBusiness: '五金零售与安装',
  },
]

/** 按统一社会信用代码 / 注册号 / 用户名查找用户 */
export function findEnterpriseUser(account, password) {
  const key = String(account || '').trim().toUpperCase()
  const user = ENTERPRISE_USERS.find(u =>
    [u.username, u.unifiedCreditCode, u.regNo].some(v => String(v || '').toUpperCase() === key)
  )
  if (!user) return { ok: false, reason: 'not-found' }
  if (String(password || '') !== user.password) return { ok: false, reason: 'wrong-password', user }
  return { ok: true, user }
}

/**
 * 仅按主体标识查找（不校验密码）。
 * 联络员 / 经营者是「验证码 / 图形验证码」登录，不输入密码，
 * 若走 findEnterpriseUser(account, '') 会因密码不匹配而恒定失败，
 * 导致所有账号都 fallback 到共享 DEMO_API_KEY，破坏用户数据隔离。
 */
export function findEnterpriseUserByAccount(account) {
  const key = String(account || '').trim().toUpperCase()
  const user = ENTERPRISE_USERS.find(u =>
    [u.username, u.unifiedCreditCode, u.regNo].some(v => String(v || '').toUpperCase() === key)
  )
  return user ? { ok: true, user } : { ok: false, reason: 'not-found' }
}

/** 按类型 key 取中文名 */
export function typeLabelOf(key) {
  return ENTERPRISE_TYPES.find(t => t.key === key)?.label || key || '未知类型'
}

/**
 * 把管理端用户管理里存储的用户资料（/api/users/me）转成前端展示/带入所需结构。
 * 关键：统一社会信用代码必须取 unified_credit_code，不能退化成 username/手机号。
 */
export function normalizeManagedUser(me = {}) {
  let custom = me.custom_fields || {}
  if (typeof custom === 'string') {
    try { custom = JSON.parse(custom || '{}') } catch { custom = {} }
  }
  const companyTypeKey = custom.companyTypeKey
    || me.companyTypeKey
    || ENTERPRISE_TYPES.find(t => t.label === me.company_type)?.key
    || ''
  const pick = (...vals) => vals.find(v => v !== undefined && v !== null && String(v).trim() !== '') ?? ''
  return {
    ...me,
    username: me.username || '',
    apiKey: me.api_key || me.apiKey || '',
    display_name: pick(me.display_name, custom.display_name),
    unifiedCreditCode: pick(me.unified_credit_code, custom.unifiedCreditCode),
    regNo: pick(custom.regNo, me.reg_no),
    companyTypeKey,
    companyType: pick(me.company_type, custom.companyType),
    companyTypeDetail: pick(custom.companyTypeDetail, typeLabelOf(companyTypeKey)),
    legalPerson: pick(me.legal_person, custom.legalPerson),
    registeredCapital: pick(me.registered_capital, custom.registeredCapital),
    businessScope: pick(me.business_scope, custom.businessScope),
    establishedDate: pick(me.established_date, custom.establishedDate),
    businessPhone: pick(me.business_phone, custom.businessPhone, me.phone),
    businessAddress: pick(me.business_address, custom.businessAddress),
    postalCode: pick(custom.postalCode, me.postal_code),
    email: pick(me.email, custom.email),
    phone: pick(me.phone, custom.phone, me.business_phone),
    operatingStatus: pick(custom.operatingStatus, me.operating_status),
    holdingType: pick(custom.holdingType, me.holding_type),
    empNum: pick(custom.empNum, me.emp_num),
    femaleEmpNum: pick(custom.femaleEmpNum, me.female_emp_num),
    mainBusiness: pick(custom.mainBusiness, me.main_business),
    parentEnterpriseName: pick(custom.parentEnterpriseName),
    parentUnifiedCreditCode: pick(custom.parentUnifiedCreditCode),
    memberNum: pick(custom.memberNum),
    farmerNum: pick(custom.farmerNum),
    newMemberNum: pick(custom.newMemberNum),
    exitMemberNum: pick(custom.exitMemberNum),
  }
}
