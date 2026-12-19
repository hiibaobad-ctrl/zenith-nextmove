export interface Observation {
  store_id: number
  hourly_sales: number[]
  hourly_stockout: number[]
}

export interface DemoCase {
  case_id: string
  dataset: string
  data_mode: string
  date: string
  decision_time: string
  city_id: number
  product_id: number
  receiving_store: number
  candidate_source_store: number
  sales_unit: string
  inventory_surplus_verified: boolean
  transfer_feasibility_verified: boolean
  hours: number[]
  observations: Observation[]
}

export interface ForecastStore {
  role: string
  store_id: number
  forecast: number
  lower: number
  upper: number
  historical_days: number
  calibration_source: string
  calibration_group_samples: number
  evidence_limited: boolean
  stockout_hours: number
}

export interface CaseForecast {
  case_id: string
  city_id: number
  product_id: number
  date: string
  decision_time: string
  forecast_horizon: string
  unit: string
  usage: string
  model: string
  uncertainty_method: string
  nominal_coverage: number
  independent_test: boolean
  stores: ForecastStore[]
}

export interface Assumptions {
  units_per_normalized: number
  selling_price: number
  fixed_transfer_cost: number
  variable_transfer_cost: number
  disposal_cost: number
  transfer_minutes: number
  remaining_minutes: number
  capacity: number
  source_reserve: number
  risk_aversion: number
  markdown_elasticity: number
  source_stock_multiplier: number
  receiver_stock: number
  source_stock: number | null
  discounts: number[]
}

export interface StrategyResult {
  strategy: string
  transfer_quantity: number
  discount: number
  expected_contribution_cny: number
  worst_contribution_cny: number
  maximum_regret_cny: number
  expected_unsold: number
  expected_unmet: number
  transfer_cost_cny: number
  risk_adjusted_score: number
  expected_gain_cny: number
  unsold_reduction: number
}

export interface DemandScenario {
  name: string
  source_demand: number
  receiver_demand: number
  weight: number
}

export interface StrategyDecision {
  case_id: string
  data_mode: string
  source_store: number
  receiving_store: number
  source_stock: number
  receiver_stock: number
  maximum_feasible_transfer: number
  strategies_evaluated: number
  scenarios_evaluated: number
  simulation_count: number
  limited_evidence: boolean
  requires_human_review: boolean
  assumptions: Assumptions
  scenario_weights_are_assumed: boolean
  scenarios: DemandScenario[]
  recommendation: StrategyResult
  baseline: StrategyResult
  alternatives: StrategyResult[]
}

export interface Counterfactual {
  case_id: string
  variable: string
  value: number | string
  original_strategy: string
  updated_strategy: string
  original_quantity: number
  updated_quantity: number
  original_discount: number
  updated_discount: number
  strategy_changed: boolean
  action_changed: boolean
  previous_feasible: boolean
  source_stock: number
  receiver_stock: number
  maximum_transfer: number
  expected_gain_cny: number
  expected_contribution_cny: number
  max_regret_cny: number
  expected_unsold: number
  expected_unmet: number
  transfer_cost_cny: number
  score_advantage: number
  contribution_difference_cny: number
  review_required: boolean
  feasible_actions: number
  simulations: number
  assumptions: Assumptions
  alternatives: StrategyResult[]
}

export interface CounterfactualSet {
  case_id: string
  data_mode: string
  baseline_assumptions: Assumptions
  baseline: StrategyResult
  counterfactuals: Counterfactual[]
}

export interface EvidenceNode {
  id: string
  label: string
  kind: string
  value: unknown
  source: string
  status: string
}

export interface EvidenceEdge {
  id: string
  source: string
  target: string
}

export interface EvidenceGraph {
  case_id: string
  is_dag: boolean
  traceable: boolean
  node_count: number
  edge_count: number
  nodes: EvidenceNode[]
  edges: EvidenceEdge[]
}

export interface RevisedAction {
  strategy: string
  quantity: number
  discount: number
  expected_contribution_cny: number
}

export interface ResolutionOutcome {
  signal: string
  probability: number
  revised_action: RevisedAction
  quantity_change: number
  posterior_weights: number[]
}

export interface ResolutionOption {
  id: string
  label: string
  target: string
  accuracy: number
  cost_cny: number
  delay_minutes: number
  gross_evsi_cny: number
  modeled_delay_loss_cny: number
  net_value_cny: number
  outcomes: ResolutionOutcome[]
}

export interface ResolutionDecision {
  case_id: string
  mode: string
  objective: string
  risk_adjusted_reference: StrategyResult
  immediate_action: RevisedAction
  evpi_cny: number
  resolution: string
  recommended_investigation: string
  best_net_value_cny: number
  options: ResolutionOption[]
  signal_accuracy_is_assumed: boolean
  costs_are_assumed: boolean
  delay_model: string
  requires_human_review: boolean
}

export interface CaseBundle {
  caseId: string
  historical: DemoCase
  forecast: CaseForecast
  strategy: StrategyDecision
  counterfactual: CounterfactualSet
  evidence: EvidenceGraph
  resolution: ResolutionDecision
}
