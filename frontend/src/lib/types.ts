export type Profile = {
  passport: string;
  residence: string;
  currency: string;
  home: string;
  documents: string[];
};

export type Step = { id: string; label: string; status: "running" | "done" | "error"; summary?: string };

export type StampData = { text: string; sub: string; tone: "ok" | "action" | "check" | "visa" };
export type FlightData = {
  origin: string;
  origin_city: string;
  destination: string;
  destination_city: string;
  via: { code: string; city: string }[];
  carriers: string[];
  price: number;
  currency: string;
  dates: { aller: string; retour?: string | null };
  transit_ok: boolean;
  transit_problems: string[];
  warnings: string[];
  live: boolean;
  note: string | null;
  source: string;
};
export type BudgetLine = { label: string; eur: number; target: number };
export type BudgetData = {
  currency: string;
  lines: BudgetLine[];
  total_eur: number;
  total_target: number;
  rates_date: string;
  rates_live: boolean;
  sources: string[];
};

export type Widget =
  | { kind: "stamp"; data: StampData }
  | { kind: "flight"; data: FlightData }
  | { kind: "budget"; data: BudgetData }
  | { kind: "checklist"; data: { items: string[] } }
  | { kind: "followups"; data: { questions: string[] } };

export type Source = {
  n: number;
  ref: string;
  id: string;
  title: string;
  publisher: string;
  country: string;
  kind: string;
  url: string;
  read_on: string | null;
};

export type ChatEvent =
  | ({ type: "step" } & Partial<Step> & { id: string })
  | ({ type: "widget" } & Widget)
  | { type: "text"; delta: string }
  | { type: "final"; text: string; sources: Source[]; stats: { tool_calls: number; seconds: number } }
  | { type: "error"; message: string };

export type UserMessage = { role: "user"; text: string };
export type AssistantMessage = {
  role: "assistant";
  text: string;
  steps: Step[];
  widgets: Widget[];
  sources: Source[];
  status: "streaming" | "done" | "error";
  error?: string;
  /** Pour les mesures d'utilité : la question à laquelle répond ce message. */
  question: string;
};
export type Message = UserMessage | AssistantMessage;

export type Conversation = { id: string; title: string; createdAt: number; messages: Message[] };
