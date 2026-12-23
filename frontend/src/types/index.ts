export type Plan = "Premium" | "Business" | "Free";
export type BillingCycle = "Monthly" | "Annual";
export type CustomerStatus = "active" | "past_due" | "cancelled";
export type RiskBand = "low" | "medium" | "high" | "critical";
export type DateRange = "7d" | "30d" | "90d" | "12m";

export interface RiskDriver {
  label: string;
  detail: string;
  /** Contribution to the score, 0 to 1. Drivers sum to the score. */
  points: number;
}

export interface Customer {
  id: string;
  name: string;
  company: string;
  email: string;
  city: string;
  plan: Plan;
  billingCycle: BillingCycle;
  seats: number;
  /** Monthly recurring revenue in INR. */
  mrr: number;
  signupDate: string;
  cancelledDate: string | null;
  status: CustomerStatus;
  /** 0 to 100. */
  engagement: number;
  lastActiveDays: number;
  paymentFailures90d: number;
  supportTickets90d: number;
  /** Likelihood of cancelling in the next 30 days, 0 to 1. */
  churnProbability: number;
  riskBand: RiskBand;
  riskDrivers: RiskDriver[];
  revenueToDate: number;
  /** Expected revenue over the next 12 months. */
  predictedLtv: number;
  /** revenueToDate + predictedLtv. */
  ltv: number;
  /** Weekly active sessions, oldest first. */
  weeklyUsage: number[];
}

export type CustomerSortKey =
  | "name" | "plan" | "status" | "mrr" | "engagement" | "churnProbability" | "ltv" | "signupDate";

export interface SortState<K extends string = string> {
  key: K;
  direction: "asc" | "desc";
}

export interface CustomerQuery {
  search?: string;
  plan?: Plan | "all";
  /** "current" is everyone who has not cancelled. */
  status?: CustomerStatus | "current" | "all";
  risk?: RiskBand | "all";
  segment?: SegmentId | "all";
  sort?: SortState<CustomerSortKey>;
  page?: number;
  pageSize?: number;
}

export interface Paginated<T> {
  rows: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface TimelinePoint {
  label: string;
  period: string;
  customers: number;
  mrr: number;
  newCustomers: number;
  churned: number;
  /** Cancellations as a share of customers at the start, scaled to 30 days. */
  churnRate: number;
}

export type MetricFormat = "number" | "percent" | "currency" | "decimal";

export interface Kpi {
  id: string;
  label: string;
  value: number;
  format: MetricFormat;
  /** Relative change, or percentage points when `changeUnit` is "pts". */
  change: number;
  changeUnit: "%" | "pts";
  higherIsBetter: boolean;
  trend: number[];
}

export interface PlanShare {
  plan: Plan;
  customers: number;
  mrr: number;
  share: number;
}

export interface DashboardData {
  kpis: Kpi[];
  growth: TimelinePoint[];
  plans: PlanShare[];
  atRisk: Customer[];
  revenueImpact: {
    atRiskCustomers: number;
    atRiskMrr: number;
    result: SimulationResult;
  };
}

export interface Bucket {
  label: string;
  count: number;
  /** Longer description for tooltips. */
  period?: string;
  band?: RiskBand;
}

export interface RiskBandSummary {
  band: RiskBand;
  customers: number;
  mrr: number;
  averageProbability: number;
}

export interface ChurnData {
  churnRate: number;
  previousChurnRate: number;
  churned: number;
  mrrLost: number;
  atRiskCustomers: number;
  atRiskMrr: number;
  trend: TimelinePoint[];
  distribution: Bucket[];
  bands: RiskBandSummary[];
  drivers: { label: string; customers: number; averagePoints: number }[];
  byPlan: { plan: Plan; churnRate: number; churned: number }[];
  highRisk: Customer[];
}

export interface LtvData {
  averageLtv: number;
  averagePredicted: number;
  averageToDate: number;
  totalPredicted: number;
  distribution: Bucket[];
  byPlan: { plan: Plan; customers: number; toDate: number; predicted: number; mrr: number }[];
  tiers: { label: string; description: string; customers: number; ltv: number; share: number }[];
  top: Customer[];
}

export type SegmentId =
  | "premium" | "business" | "free" | "high-value" | "at-risk"
  | "power-users" | "steady" | "drifting" | "dormant";

export interface Segment {
  id: SegmentId;
  name: string;
  group: "Plan" | "Value and risk" | "Engagement";
  rule: string;
  customers: number;
  share: number;
  mrr: number;
  averageLtv: number;
  averageEngagement: number;
  averageRisk: number;
  planMix: Record<Plan, number>;
  top: Customer[];
}

export type CampaignStatus = "draft" | "scheduled" | "active" | "paused" | "completed";
export type CampaignChannel = "Email" | "In-app" | "WhatsApp" | "Account manager call";
export type OfferType = "Discount" | "Plan upgrade trial" | "Onboarding session" | "No offer";

export interface CampaignResults {
  contacted: number;
  opened: number;
  accepted: number;
  retained: number;
  /** Retention of contacted customers, 0 to 1. */
  treatedRetention: number;
  /** Retention of the holdout group, 0 to 1. */
  holdoutRetention: number;
  revenueRetained: number;
  spend: number;
  weekly: { label: string; contacted: number; accepted: number }[];
}

export interface Campaign {
  id: string;
  name: string;
  segment: SegmentId;
  channel: CampaignChannel;
  offer: OfferType;
  discountPercent: number;
  message: string;
  status: CampaignStatus;
  startDate: string;
  endDate: string;
  audience: number;
  holdoutPercent: number;
  owner: string;
  results: CampaignResults | null;
}

export type CampaignInput = Omit<Campaign, "id" | "audience" | "owner" | "results">;

export interface SimulationInputs {
  /** Lowest risk band to include. Higher bands are always included. */
  minimumBand: Exclude<RiskBand, "low">;
  reachPercent: number;
  saveRatePercent: number;
  discountPercent: number;
  discountMonths: number;
  costPerCustomer: number;
  horizonMonths: number;
}

export interface SimulationPool {
  customers: number;
  mrr: number;
  /** Assumed share of the pool that cancels each month. */
  monthlyChurn: number;
}

export interface SimulationResult {
  pool: SimulationPool;
  reached: number;
  retained: number;
  grossSaved: number;
  discountCost: number;
  contactCost: number;
  netSaved: number;
  returnOnSpend: number | null;
  breakEvenMonth: number | null;
  months: { label: string; baseline: number; scenario: number; cumulativeNet: number }[];
}

export interface Scenario {
  id: string;
  name: string;
  inputs: SimulationInputs;
}

export interface ChatTable {
  columns: string[];
  rows: string[][];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  table?: ChatTable;
  links?: { label: string; href: string }[];
  /** Why the reply came from keyword matching and not from Gemini. */
  note?: string;
  failed?: boolean;
  at: number;
}

export interface Conversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  updatedAt: number;
}

export type AssistantReply = Pick<ChatMessage, "text" | "table" | "links" | "note">;

export type ReportId = "analytics" | "churn" | "ltv" | "revenue";

export interface Report {
  id: ReportId;
  name: string;
  description: string;
  period: string;
  summary: { label: string; value: string }[];
  chart: { label: string; value: number }[];
  chartTitle: string;
  chartFormat: MetricFormat;
  columns: { key: string; label: string; numeric: boolean }[];
  rows: Record<string, string | number>[];
}

export interface ModelRun {
  version: string;
  date: string;
  algorithm: string;
  rows: number;
  durationMinutes: number;
  score: number;
  status: "deployed" | "archived" | "failed";
}

export interface ModelMetric {
  id: string;
  label: string;
  help: string;
  value: number;
  baseline: number;
  format: "decimal" | "currency";
  higherIsBetter: boolean;
}

export interface ModelInfo {
  id: "churn" | "ltv";
  name: string;
  target: string;
  algorithm: string;
  baselineAlgorithm: string;
  version: string;
  split: string;
  features: number;
  trainedOn: string;
  status: "healthy" | "watch";
  statusReason: string;
  primaryMetric: string;
  metrics: ModelMetric[];
  runs: ModelRun[];
  evaluationTitle: string;
  evaluation: { label: string; predicted: number; actual: number }[];
  importance: { label: string; value: number }[];
}

export interface AppNotification {
  id: string;
  title: string;
  detail: string;
  href: string;
  when: string;
}

export interface ProfileSettings {
  name: string;
  phone: string;
}

export type UserRole = "admin" | "member" | "viewer";

/** The signed-in user and the company they belong to. */
export interface Account {
  user: ProfileSettings & { id: number; email: string; role: UserRole; username: string; phoneVerified: boolean; twoFactor: boolean; hasPassword: boolean };
  organization: OrganizationSettings & { id: number };
  /** False until the company has at least one customer. */
  hasData: boolean;
  /** The sign-in before this one. */
  lastLogin: { at: string; device: string } | null;
}

/** What the server has set up. The login page only offers these. */
export interface AuthOptions {
  google: boolean;
  github: boolean;
  sms: boolean;
  /** "console" means codes appear in the API's window. */
  email: "email" | "console" | "off";
}

export interface CodeSent {
  email: string;
  token: string | null;
  expiresIn: number;
  resendIn: number;
}

export interface LoginResult {
  step: "done" | "two_factor" | "verify_email" | "email_code";
  account: Account | null;
  verify: CodeSent | null;
}

export interface SignupInput {
  name: string;
  username: string;
  email: string;
  phone: string;
  password: string;
}

export interface DeviceSession {
  id: number;
  device: string;
  ipAddress: string | null;
  createdAt: string;
  lastSeenAt: string;
  current: boolean;
}

export interface LoginEvent {
  id: number;
  succeeded: boolean;
  method: string;
  device: string;
  ipAddress: string | null;
  warning: "new_device" | "after_wrong_passwords" | null;
  createdAt: string;
}

export interface OrganizationSettings {
  name: string;
  website: string;
  industry: string;
  size: string;
  timezone: string;
}

export interface NotificationSettings {
  riskAlerts: boolean;
  campaignUpdates: boolean;
  weeklySummary: boolean;
  modelAlerts: boolean;
  riskThreshold: number;
}

/* Importing a company's CSV files. */

export type ImportKind = "customers" | "usage" | "payments" | "tickets";

export interface ImportField {
  key: string;
  label: string;
  help: string;
  required: boolean;
}

export interface ImportProblem {
  /** The row's number in a spreadsheet, where the column names are row 1. */
  row: number;
  column: string;
  value: string;
  message: string;
}

/** The choices someone makes about a file. Empty ones are worked out from the file. */
export interface ImportChoices {
  /** Our field to the file's column. */
  mapping?: Record<string, string | null>;
  /** The company's own plan names to ours. */
  plans?: Record<string, Plan>;
  dateOrder?: "auto" | "day" | "month";
}

export interface ImportPreview {
  columns: string[];
  samples: Record<string, string[]>;
  fields: ImportField[];
  mapping: Record<string, string | null>;
  /** Labels of required fields without a column. Rows aren't checked until this is empty. */
  missing: string[];
  rows: number;
  goodRows: number;
  badRows: number;
  newCustomers: number;
  updatedCustomers: number;
  /** At most 1,000. `badRows` is always the full count. */
  problems: ImportProblem[];
  plans: { name: string; customers: number; plan: Plan }[];
  dateOrder: "day" | "month";
  dateOrderSure: boolean;
  dateExample: { text: string; date: string } | null;
}

export interface ImportResult {
  saved: number;
  skipped: number;
  created: number;
  updated: number;
}

export interface TrainingState {
  status: "idle" | "running" | "done" | "failed";
  results: { id: "churn" | "ltv"; name: string; status: "deployed" | "not_better" | "skipped"; message: string }[];
  /** What went wrong, when it failed on this computer. */
  error: string | null;
}

export interface ImportOverview {
  isDemo: boolean;
  asOf: string | null;
  files: { kind: ImportKind; rows: number; customers: number; first: string | null; last: string | null }[];
  warnings: string[];
  /** Null while the simple formula is in use. */
  churnModel: { version: string; trainedOn: string } | null;
  ltvModel: { version: string; trainedOn: string } | null;
  training: TrainingState;
}
