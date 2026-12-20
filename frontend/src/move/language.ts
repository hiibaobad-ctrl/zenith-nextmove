
import { createContext, useContext } from 'react'

export const Chinese = createContext(false)

const terms: Record<string, string> = {
  'verified_checks': '核验检查已通过',
  'trained': '已训练',
  'simulated': '已模拟',
  'review_required': '需要复核',
  'predicted': '已预测',
  'passed': '已通过',
  'observed': '已观测',
  'limited': '有限',
  'group_calibrated': '群组校准',
  'computed': '已计算',
  'assumed': '基于假设',
  'Markdown elasticity': '降价弹性',
  'Risk aversion': '风险厌恶系数',
  'Source stock multiplier': '调出门店库存倍数',
  // Navigation
  'Live Simulation': '实时模拟',
  'Demo Mode': '演示模式',
  Overview: '概览',
  Evidence: '决策依据',
  'Explore Live Demo': '体验互动演示',
  'How NEXTMOVE works': 'NEXTMOVE 如何运作',
  'Technical details': '技术细节',
  Back: '返回',
  Retry: '重试',

  // Story chapters
  'The imbalance': '供需失衡',
  'The signal': '需求信号',
  'The source': '库存来源',
  'The decision': '调拨决策',
  'The evidence': '决策依据',

  // Business scenario
  'One store has too little. Another may have enough.':
    '一家门店库存不足，另一家门店或许有可调配的库存。',
  'Illustrative business scenario': '示例业务情境',

  'When one store runs short, another may have the answer.':
    '一家门店出现缺货时，另一家门店或许能提供解决方案。',
  'See where demand is rising.': '识别需求增长的门店。',
  'Find stock that can help.': '寻找可调配的库存。',
  'Make every unit count.': '让每一单位库存发挥价值。',
  'A clearer way to make stock decisions.': '让库存决策更加清晰。',

  'NEXTMOVE helps businesses respond to changing demand and make better use of available stock.':
    'NEXTMOVE 帮助企业应对需求变化，更合理地利用现有库存。',
  'Every recommendation connects historical data, demand forecasts and business assumptions to a clear decision.':
    '每项建议都结合历史数据、需求预测和经营假设，为库存决策提供清晰依据。',
  'Turn changing business conditions into evidence-backed decisions.':
    '将不断变化的经营状况转化为有数据支持的决策。',

  'Read the demand signal.': '识别需求信号。',
  'Move stock where it matters.': '让库存流向真正需要它的门店。',
  'Follow the evidence.': '追溯决策依据。',

  // Story data
  Store: '门店',
  Hours: '小时',
  hours: '小时',
  'Hours without enough stock': '库存不足时长',
  'Demand forecasts help identify where stock is needed.':
    '通过需求预测，识别哪些门店需要补充库存。',
  'Available stock': '可用库存',
  'NEXTMOVE checks available stock and existing reserves before recommending a transfer.':
    '在提出调拨建议前，NEXTMOVE 会检查可用库存及预留数量。',
  'Estimated additional contribution': '预计新增贡献',
  'Recommended transfer': '建议调拨数量',
  'A recommendation based on the selected business scenario.':
    '根据所选经营情境生成的建议。',
  'Illustrative stores': '示意门店',

  // Overview
  'Normalized units': '标准化单位',
  Transfer: '调拨',
  'hours out of stock in the observed period': '小时缺货（历史观测期）',
  'Rebalance stock before closing': '在营业结束前调配库存',
  'Limited receiver history': '接收门店历史数据有限',

  // How NEXTMOVE works
  'From store demand to a practical recommendation, NEXTMOVE connects the information needed to make better stock decisions.':
    '从门店需求分析到实际调拨建议，NEXTMOVE 整合关键经营信息，帮助企业做出更合理的库存决策。',
  'Understand store demand': '了解门店需求',
  'See which stores need more stock.': '识别哪些门店需要补充库存。',
  'Find available stock': '寻找可调配库存',
  'Identify stores that may have stock to share.':
    '找出可能拥有可调配库存的门店。',
  'Compare possible actions': '比较可行方案',
  'Evaluate transfers and other business options.':
    '比较库存调拨及其他经营方案。',
  'Recommend a decision': '生成决策建议',
  'Choose an action based on expected business contribution.':
    '根据预期经营贡献选择更合适的方案。',

  // Decision Lab
  'Decision Lab': '决策实验室',
  'Simulated data': '模拟数据',
  'Precomputed simulations': '预计算模拟',
  'Custom inputs': '自定义参数',
  'Reset inputs': '重置参数',
  'Change one condition to compare its effect.':
    '改变一个条件，对比决策变化。',
  'Business case': '业务案例',
  Product: '商品',
  Variable: '变量',
  Scenario: '情境',
  Original: '原始方案',
  Selected: '所选方案',
  Difference: '差值',
  'Strategy comparison': '策略对比',
  'Decision intelligence': '智能决策分析',
  'Strategies evaluated': '项策略已评估',
  Recommended: '推荐方案',
  'Risk-adjusted score': '风险调整得分',

  Strategy: '策略',
  Action: '操作',
  Changed: '已改变',
  Unchanged: '未改变',

  // Strategies
  partial_transfer: '部分调拨',
  maximum_transfer: '最大量调拨',
  hybrid: '调拨与降价',
  hold: '维持现状',
  markdown: '降价',
  'Partial transfer': '部分调拨',
  'Maximum transfer': '最大量调拨',
  Hybrid: '调拨与降价',
  'Hold stock': '维持库存',

  // Recommendations
  'Recommended action': '建议操作',
  'Expected contribution': '预期经营贡献',
  'Expected gain': '预期增益',
  Contribution: '贡献',
  Discount: '折扣幅度',
  'Worst contribution': '最低贡献',
  'Maximum regret': '最大后悔值',
  'Expected unsold': '预计未售量',
  'Expected unmet demand': '预计未满足需求',
  'Unsold reduction': '未售量减少',
  Recommendation: '建议',

  // Variables
  delivery_minutes: '配送时间',
  source_stock_multiplier: '调出店库存倍数',
  receiver_stock_multiplier: '接收店库存倍数',
  fixed_transfer_cost: '固定调拨成本',
  variable_transfer_cost: '单位调拨成本',
  risk_aversion: '风险厌恶系数',
  markdown_elasticity: '降价弹性',
  combined_stress: '组合情境',

  // Scenarios
  supply_shortage: '供应不足',
  late_expensive_delivery: '延迟且高成本配送',
  receiver_restocked: '接收门店已补货',
  large_surplus: '大量余货',
  rapid_low_cost_delivery: '低成本快速配送',
  disrupted_transport: '运输受阻',

  // Financial assumptions
  Assumptions: '假设条件',
  'Selling price': '售价',
  'Fixed cost': '固定成本',
  'Variable cost': '单位变动成本',
  'Disposal cost': '处理成本',
  'Transfer cost': '调拨费用',
  'Conversion per normalized unit': '每标准化单位换算量',
  Capacity: '运力',
  'Source stock': '调出库存',
  'Receiver stock': '接收库存',
  Reserve: '预留量',
  'Minutes remaining': '剩余分钟',
  'Delivery minutes': '配送分钟',
  min: '分钟',

  // Evidence
  'Historical data': '历史数据',
  'Historical observations': '历史观测数据',
  'Demand forecasts': '需求预测',
  'Evidence graph': '证据图谱',
  'Original case graph': '原始案例图谱',
  'Original case': '原始案例',
  'Selected assumptions': '所选情境假设',
  'Computed checks': '计算检查',
  'Demand estimation model': '需求估计模型',
  'Receiver demand forecast': '接收店需求预测',
  'Receiver uncertainty': '接收店不确定性',
  'Source demand forecast': '调出店需求预测',
  'Source uncertainty': '调出店不确定性',
  'Operational assumptions': '运营假设',
  'Simulated demand scenarios': '模拟需求情境',
  'Risk-adjusted decision score': '风险调整决策评分',
  'Operational verification': '运营条件计算检查',
  'Evidence review': '证据复核',
  'Graph traceable': '图谱可追溯',

  // Explanations
  'Why this decision?': '为什么选择此方案？',
  'Why this number?': '数值依据',
  'How is this calculated?': '计算依据',
  'See how we know': '查看计算依据',

  why: '模型根据风险调整评分选择方案，兼顾预期贡献与错失更优方案的风险。调拨可以缓解缺货，但也会增加费用。若配送成本升高，维持库存或降价可能更合适。',
  risk: '最低贡献是所有模拟需求情境中的最低结果。最大后悔值是与事后最佳方案相比的最大贡献差距。',
  score: '评分反映预期贡献扣除按风险偏好加权的最大后悔值。差值以原始建议为基准。',
  gain: '模型比较推荐调拨方案与维持现状时的预期贡献。',
  cost: '人民币输入均为假设值。调拨费用为模型记录的固定成本与单位变动成本之和。',
  graph: '计算链路仅针对原始案例，不代表已经完成实际门店核实。',
  pick: '每次测试一个预计算情境。',
  plain: '原始建议',
  sim: '模拟建议',
  evidenceIntro: '了解这项建议是如何得出的。',
  evidenceSummary: '历史销量、需求预测和模拟情境共同支持这项建议。',

  // Status
  Automatic: '自动',
  'Human review required': '需人工复核',
  'No review flagged': '未标记复核',
  'Real-world checks pending': '待现场核实',
  'Model checks': '模型检查',
  'Demand range': '需求区间',

  // Other
  'Allow markdown': '允许降价',
  'Assumed demand weights · source / receiver': '假设需求权重 · 调出店 / 接收店',
  'Original workspace': '原版工作区',
  'Reading case files…': '正在读取案例…',
  'Case data unavailable': '案例数据不可用',
  'Scenario unavailable': '情境不可用',
  'Calculating and checking evidence…': '正在计算并核验证据…',
  'Can the other store help?': '另一家店能调货吗？',
  'Maximum modeled transfer': '模型调拨上限',

  // Live simulation messages
  liveHint: '调整参数后，系统将重新计算建议并核验证据。',
  offlineHint: '尚未配置 API 地址，可使用预计算模拟。',
  liveFailed: '无法获取实时结果，已切换至演示模式。',
  liveGraph: '本次计算已完成检查，但实际门店条件仍需确认。',
  stockHint: '库存以标准化单位计，金额以人民币计。',
  invalidInputs: '请检查参数范围。库存和运力须为整数，售价须大于零。',

  // Main page copy
  headline: '在生鲜变质前，',
  accent: '找准下一策。',
  check: '请核实调出门店余量、实际库存数量和配送可行性。所有数量均已标准化。',
  model: '模拟贡献并非实际利润。增益以同一情境下维持现状为基准。',

  Yes: '是',
  No: '否',
  low: '低',
  central: '中',
  high: '高',
  stress_low: '极低',
  stress_high: '极高',
  'Receiving store': '接收门店',
  'Source store': '调出门店',
  'A shortage at one store may be an opportunity at another.': '一家门店出现缺货，可能意味着另一家门店有可调配的库存。',
  'Historical observations show when the receiving store experienced stock shortages.': '历史观测数据展示了接收门店出现库存短缺的时段。',
  'Demand forecasts help estimate where additional stock may be needed.': '需求预测帮助判断哪些门店可能需要补充库存。',
  'NEXTMOVE evaluates available inventory, existing reserves and transfer capacity to calculate a feasible stock redistribution quantity between stores.':
    'NEXTMOVE 综合评估可用库存、现有预留量与调拨运力，计算门店之间可行的库存调拨数量。',
  'Evidence chain': '证据链',
  'Historical observations inform forecasts. Simulated scenarios and operational assumptions are then used to compare possible actions.': '历史观测数据用于需求预测，再结合模拟情境和运营假设比较不同方案。',
  'NEXTMOVE combines historical observations, demand forecasts, inventory constraints and scenario analysis to evaluate strategies and generate actionable stock decisions.':
    'NEXTMOVE 整合历史观测数据、需求预测、库存约束与情境分析，评估不同策略并生成可执行的库存决策。',
  'Historical observations unavailable': '暂无历史观测数据',


  // Additional Chinese interface translations
  'Needs replenishment': '需要补货',
  'Observed stockout duration': '缺货观测时长',
  'Potential stock source': '潜在库存来源',
  'Recorded stock': '记录库存量',
  'Reserved units': '预留数量',
  'Source store inventory': '调出门店库存',
  'Standardized units': '标准化单位',
}

const en: Record<string, string> = {
  liveHint: 'Change the conditions to recalculate the recommendation and check the result.',
  offlineHint: 'No API URL is configured. Stored simulations are available.',
  liveFailed: 'Live results could not be retrieved. Demo Mode is showing saved results.',
  liveGraph: 'Checks cover this simulation. Store conditions still require confirmation.',
  stockHint: 'Stock is measured in normalized units and financial values in CNY.',
  invalidInputs: 'Check input limits. Stock and capacity require whole numbers. Selling price must be positive.',

  headline: 'Know your smartest move',
  accent: 'before the stock goes bad.',
  check: 'Verify surplus, physical counts and delivery feasibility. All quantities are normalized.',
  model: 'Modeled contribution is not realized profit. Gain compares with holding stock under the same conditions.',

  why: 'The model favors the highest risk-adjusted score, balancing weighted average contribution against the risk of missing a better action. Transfers can reduce unmet demand but add cost. Higher delivery costs may favor holding or discounting instead.',
  risk: 'Worst contribution is the lowest result across modeled demand scenarios. Maximum regret is the largest gap to the best action in hindsight.',
  score: 'The score reflects expected contribution less maximum regret weighted by risk aversion. Differences compare with the original recommendation.',
  cost: 'CNY inputs are assumptions. Transfer cost is the stored total of applicable fixed and variable charges.',
  graph: 'Computational traceability covers the original case only. It does not verify store conditions.',
  gain: 'The model compares expected contribution from the recommended transfer with holding stock.',
  pick: 'Test one stored scenario at a time.',
  plain: 'Original recommendation',
  sim: 'Simulated recommendation',
  evidenceIntro: 'See how the recommendation is built.',
  evidenceSummary: 'Historical sales, demand forecasts and simulated scenarios support the recommendation.',
  // Additional English interface and evidence translations
  'hours': 'Hours',
  'min': 'Minutes',
  'Demand estimation model': 'Demand estimation model',
  'Evidence review': 'Evidence review',
  'Historical observations': 'Historical observations',
  'Operational assumptions': 'Operational assumptions',
  'Operational verification': 'Operational verification',
  'Receiver demand forecast': 'Receiving-store demand forecast',
  'Receiver uncertainty': 'Receiving-store forecast uncertainty',
  'Recommended action': 'Recommended action',
  'Risk-adjusted decision score': 'Risk-adjusted decision score',
  'Simulated demand scenarios': 'Simulated demand scenarios',
  'Source demand forecast': 'Source-store demand forecast',
  'Source uncertainty': 'Source-store forecast uncertainty',
  'assumed': 'Assumed',
  'computed': 'Computed',
  'group_calibrated': 'Group-calibrated',
  'limited': 'Limited',
  'observed': 'Observed',
  'passed': 'Passed',
  'predicted': 'Predicted',
  'review_required': 'Human review required',
  'simulated': 'Simulated',
  'trained': 'Trained',
  'verified_checks': 'Verification checks passed',
  'Understand store demand': 'Understand store demand',
  'See which stores need more stock.': 'Identify stores that need replenishment.',
  'Find available stock': 'Find available stock',
  'Identify stores that may have stock to share.': 'Identify stores with potentially transferable stock.',
  'Compare possible actions': 'Compare possible actions',
  'Evaluate transfers and other business options.': 'Evaluate transfers and alternative business options.',
  'Recommend a decision': 'Recommend a decision',
  'Choose an action based on expected business contribution.': 'Select the action with the strongest modeled business contribution.',

  // English strategy and scenario labels
  'partial_transfer': 'Partial transfer',
  'maximum_transfer': 'Maximum transfer',
  'hybrid': 'Transfer and markdown',
  'hold': 'Hold stock',
  'markdown': 'Markdown',
  'combined_stress': 'Combined scenario',
  'supply_shortage': 'Supply shortage',
  'late_expensive_delivery': 'Late, high-cost delivery',
  'receiver_restocked': 'Receiving store restocked',
  'large_surplus': 'Large surplus',
  'rapid_low_cost_delivery': 'Fast, low-cost delivery',
  'disrupted_transport': 'Transport disruption',

}

export function useText() {
  const zh = useContext(Chinese)

  return (key: string) =>
    zh
      ? terms[key] ?? key.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
      : en[key] ?? key.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
}
