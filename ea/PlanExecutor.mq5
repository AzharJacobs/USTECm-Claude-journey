//+------------------------------------------------------------------+
//| PlanExecutor.mq5   (magic 2701)  DEMO ONLY                       |
//| Step 7: executes Claude's plans from plans.json.                 |
//|                                                                  |
//| Reads  <terminal>\MQL5\Files\USTEC_Pipeline\plans.json  (10 s)   |
//| Writes <terminal>\MQL5\Files\USTEC_Pipeline\results.json         |
//|                                                                  |
//| Per new plan: 2 limit orders at entry (same SL), order 1 -> TP1, |
//| order 2 -> TP2 (runner). Each plan is placed once.               |
//| Rules (current_rules.md): L8 trail, L24 blackout/16:25, L28 BE.  |
//| All times in logs and files are SAST (UTC+2).                    |
//+------------------------------------------------------------------+
#property copyright "USTECm pipeline"
#property version   "1.00"
#property strict

#include <Trade\Trade.mqh>

input int    InpMagic          = 2701;             // Magic number
input string InpFolder         = "USTEC_Pipeline"; // Folder inside this terminal's MQL5\Files
input int    InpPollSeconds    = 10;               // plans.json poll
input int    InpMaxFileAgeMin  = 120;              // plans.json older than this: no NEW orders
input int    InpMaxHeartbeatMin = 10;             // heartbeat.txt older than this: no new orders, cancel pending
input double InpDefaultLot     = 0.05;             // lot per order if the plan has none
input double InpBreakevenR     = 1.5;              // L28: +1.5R with TP1 not hit -> SL to entry
input int    InpSwingN         = 2;                // 15m swing = N bars each side (runner trail, L8)
input int    InpServerUtcHours = 0;                // Broker server offset from UTC (Exness = 0)

#define SAST_OFFSET_H 2

CTrade g_trade;
string g_plansFile;
string g_resFile;
bool   g_parseOk = false;
bool   g_lastFresh = true;
bool   g_lastDataOk = true;
string g_lastMsg = "";

struct Plan
{
   string   id;
   string   symbol;
   bool     buy;
   double   zlow, zhigh, entry, sl, tp1, tp2, lot;
   int      version;
   datetime expiry;      // SAST
};
Plan g_plans[];

//+------------------------------------------------------------------+
//| time helpers                                                     |
//+------------------------------------------------------------------+
datetime SastNow()                 { return TimeGMT() + SAST_OFFSET_H * 3600; }
datetime ServerToSast(datetime t)  { return t - InpServerUtcHours * 3600 + SAST_OFFSET_H * 3600; }
datetime SastToServer(datetime t)  { return t - SAST_OFFSET_H * 3600 + InpServerUtcHours * 3600; }

string FmtSast(datetime t)
{
   string s = TimeToString(t, TIME_DATE | TIME_SECONDS);
   StringReplace(s, ".", "-");
   return s;
}

int MinOfDay(datetime t) { MqlDateTime d; TimeToStruct(t, d); return d.hour * 60 + d.min; }
bool InBlackout(datetime sast) { int m = MinOfDay(sast); return m >= 15 * 60 + 45 && m < 16 * 60 + 45; }   // L24
bool InProtect(datetime sast)  { int m = MinOfDay(sast); return m >= 16 * 60 + 25 && m < 16 * 60 + 45; }   // L24: 16:25

datetime SastDay(datetime t) { return t - (t % 86400); }

string Gv(const string prefix, const string id) { return StringSubstr(prefix + id, 0, 60); }

//+------------------------------------------------------------------+
//| tiny JSON helpers (plans.json has a fixed, simple shape)         |
//+------------------------------------------------------------------+
string ReadAll(const string path)
{
   int h = FileOpen(path, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(h == INVALID_HANDLE) return "";
   string s = "";
   while(!FileIsEnding(h)) s += FileReadString(h) + "\n";
   FileClose(h);
   return s;
}

// position just after the ':' that follows "key"; -1 if missing
int KeyPos(const string obj, const string key)
{
   string pat = "\"" + key + "\"";
   int p = StringFind(obj, pat);
   while(p >= 0)
   {
      int q = p + StringLen(pat);
      while(q < StringLen(obj) && (StringGetCharacter(obj, q) == ' ' || StringGetCharacter(obj, q) == '\n' || StringGetCharacter(obj, q) == '\r')) q++;
      if(q < StringLen(obj) && StringGetCharacter(obj, q) == ':') return q + 1;
      p = StringFind(obj, pat, p + 1);
   }
   return -1;
}

string GetStr(const string obj, const string key)
{
   int p = KeyPos(obj, key);
   if(p < 0) return "";
   while(p < StringLen(obj) && StringGetCharacter(obj, p) != '"') p++;
   p++;
   string out = "";
   while(p < StringLen(obj))
   {
      ushort c = StringGetCharacter(obj, p);
      if(c == '\\') { p += 2; continue; }
      if(c == '"') break;
      out += ShortToString(c);
      p++;
   }
   return out;
}

double NumAt(const string obj, int p)
{
   while(p < StringLen(obj) && (StringGetCharacter(obj, p) == ' ' || StringGetCharacter(obj, p) == '\n' || StringGetCharacter(obj, p) == '\r')) p++;
   int q = p;
   while(q < StringLen(obj))
   {
      ushort c = StringGetCharacter(obj, q);
      if(c == ',' || c == '}' || c == ']' || c == ' ' || c == '\n' || c == '\r') break;
      q++;
   }
   return StringToDouble(StringSubstr(obj, p, q - p));
}

double GetNum(const string obj, const string key, double def = 0.0)
{
   int p = KeyPos(obj, key);
   return p < 0 ? def : NumAt(obj, p);
}

bool GetZone(const string obj, double &lo, double &hi)
{
   int p = KeyPos(obj, "zone");
   if(p < 0) return false;
   int b = StringFind(obj, "[", p);
   int c = StringFind(obj, ",", b);
   if(b < 0 || c < 0) return false;
   lo = NumAt(obj, b + 1);
   hi = NumAt(obj, c + 1);
   return true;
}

datetime ParseSast(string s)   // "YYYY-MM-DD HH:MM"
{
   StringReplace(s, "-", ".");
   return StringToTime(s);
}

// Reads plans.json into g_plans. Returns false if unreadable/unparseable (then nothing is cancelled).
bool LoadPlans()
{
   ArrayResize(g_plans, 0);
   string txt = ReadAll(g_plansFile);
   if(txt == "") return false;
   int p = StringFind(txt, "\"plans\"");
   if(p < 0) return false;
   int arr = StringFind(txt, "[", p);
   if(arr < 0) return false;
   int depth = 0, start = -1;
   bool inStr = false;
   for(int i = arr + 1; i < StringLen(txt); i++)
   {
      ushort c = StringGetCharacter(txt, i);
      if(inStr) { if(c == '\\') i++; else if(c == '"') inStr = false; continue; }
      if(c == '"') { inStr = true; continue; }
      if(c == '{') { if(depth == 0) start = i; depth++; }
      else if(c == '}')
      {
         depth--;
         if(depth == 0 && start >= 0)
         {
            string obj = StringSubstr(txt, start, i - start + 1);
            Plan pl;
            pl.id     = GetStr(obj, "id");
            pl.version = (int)GetNum(obj, "version", 0);
            pl.symbol = GetStr(obj, "symbol");
            string dir = GetStr(obj, "direction");
            StringToLower(dir);
            pl.buy    = (dir == "buy");
            pl.entry  = GetNum(obj, "entry");
            pl.sl     = GetNum(obj, "sl");
            pl.tp1    = GetNum(obj, "tp1");
            pl.tp2    = GetNum(obj, "tp2");
            pl.lot    = GetNum(obj, "lot", InpDefaultLot);
            pl.expiry = ParseSast(GetStr(obj, "expiry_sast"));
            if(!GetZone(obj, pl.zlow, pl.zhigh)) { pl.zlow = pl.entry; pl.zhigh = pl.entry; }
            if(pl.id != "" && pl.symbol != "" && (dir == "buy" || dir == "sell"))
            {
               int n = ArraySize(g_plans);
               ArrayResize(g_plans, n + 1);
               g_plans[n] = pl;
            }
            start = -1;
         }
      }
      else if(c == ']' && depth == 0) break;
   }
   return true;
}

//+------------------------------------------------------------------+
//| results.json (append-only event log; one record per change)      |
//+------------------------------------------------------------------+
string Esc(string s)
{
   StringReplace(s, "\\", "/");
   StringReplace(s, "\"", "'");
   StringReplace(s, "\r", " ");
   StringReplace(s, "\n", " ");
   return s;
}

string JNum(double v, int digits = 2) { return DoubleToString(v, digits); }

void AppendResult(const string status, const string planId, ulong ticket, const string symbol, const string dir,
                  double entry, double exitPrice, double sl, double tp, double lot,
                  datetime openSast, datetime closeSast, double profit, double rMult, const string reason)
{
   static int ctr = 0;
   ctr++;
   int dg = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
   if(dg <= 0) dg = 2;
   string id = StringFormat("%I64u-%s-%I64d-%d", ticket, status, (long)TimeGMT(), ctr);
   string rec = "{\"event_id\":\"" + id + "\",\"time_sast\":\"" + FmtSast(SastNow()) + "\""
              + ",\"status\":\"" + status + "\",\"plan_id\":\"" + Esc(planId) + "\""
              + ",\"ticket\":" + StringFormat("%I64u", ticket)
              + ",\"symbol\":\"" + symbol + "\",\"direction\":\"" + dir + "\""
              + ",\"entry_price\":" + JNum(entry, dg)
              + ",\"exit_price\":" + (exitPrice > 0 ? JNum(exitPrice, dg) : "null")
              + ",\"sl\":" + JNum(sl, dg) + ",\"tp\":" + JNum(tp, dg) + ",\"lot\":" + JNum(lot, 2)
              + ",\"open_sast\":" + (openSast > 0 ? "\"" + FmtSast(openSast) + "\"" : "null")
              + ",\"close_sast\":" + (closeSast > 0 ? "\"" + FmtSast(closeSast) + "\"" : "null")
              + ",\"profit\":" + (status == "closed" ? JNum(profit, 2) : "null")
              + ",\"result_r\":" + (status == "closed" ? JNum(rMult, 2) : "null")
              + ",\"notes\":\"" + Esc(reason) + "\"}";

   string body = ReadAll(g_resFile);
   StringReplace(body, "\r", "");
   int last = -1;
   for(int i = StringLen(body) - 1; i >= 0; i--) if(StringGetCharacter(body, i) == ']') { last = i; break; }
   string head;
   if(last < 0) head = "{\"results\":[\n" + rec + "\n]}\n";
   else
   {
      string before = StringSubstr(body, 0, last);
      int open = StringFind(before, "[");
      string inner = StringSubstr(before, open + 1);
      StringTrimLeft(inner); StringTrimRight(inner);
      head = StringSubstr(before, 0, open + 1) + (inner == "" ? "\n" : "\n" + inner + ",\n") + rec + "\n]}\n";
   }
   string tmp = g_resFile + ".tmp";
   int h = FileOpen(tmp, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) { PrintFormat("PlanExecutor: cannot write %s (%d)", tmp, GetLastError()); return; }
   FileWriteString(h, head);
   FileClose(h);
   if(!FileMove(tmp, 0, g_resFile, FILE_REWRITE))
      PrintFormat("PlanExecutor: cannot replace %s (%d)", g_resFile, GetLastError());
   PrintFormat("PlanExecutor: [%s] %s ticket %I64u %s - %s", status, planId, ticket, symbol, reason);
}

//+------------------------------------------------------------------+
//| helpers                                                          |
//+------------------------------------------------------------------+
string PlanOfComment(const string c)
{
   int p = -1;
   for(int i = StringLen(c) - 1; i >= 0; i--) if(StringGetCharacter(c, i) == '#') { p = i; break; }
   return p < 0 ? c : StringSubstr(c, 0, p);
}
int LegOfComment(const string c)
{
   int p = -1;
   for(int i = StringLen(c) - 1; i >= 0; i--) if(StringGetCharacter(c, i) == '#') { p = i; break; }
   return p < 0 ? 0 : (int)StringToInteger(StringSubstr(c, p + 1));
}

bool IsOurPosition(int i, ulong &ticket)
{
   ticket = PositionGetTicket(i);
   return ticket > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic;
}

bool SymbolHasOpenPosition(const string symbol, const string exceptPlan = "")
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t;
      if(!IsOurPosition(i, t)) continue;
      if(PositionGetString(POSITION_SYMBOL) != symbol) continue;
      if(exceptPlan != "" && PlanOfComment(PositionGetString(POSITION_COMMENT)) == exceptPlan) continue;
      return true;
   }
   return false;
}

int FindPlan(const string id)
{
   for(int i = 0; i < ArraySize(g_plans); i++) if(g_plans[i].id == id) return i;
   return -1;
}

string ReasonText(long r)
{
   switch((int)r)
   {
      case DEAL_REASON_SL:     return "stop loss";
      case DEAL_REASON_TP:     return "take profit";
      case DEAL_REASON_CLIENT: return "closed manually";
      case DEAL_REASON_EXPERT: return "closed by EA";
      case DEAL_REASON_SO:     return "stop out";
   }
   return "closed";
}

bool ModifySL(ulong ticket, double newSL, const string why)
{
   if(!PositionSelectByTicket(ticket)) return false;
   string sym = PositionGetString(POSITION_SYMBOL);
   double tp = PositionGetDouble(POSITION_TP), open = PositionGetDouble(POSITION_PRICE_OPEN);
   int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   newSL = NormalizeDouble(newSL, dg);
   if(!g_trade.PositionModify(ticket, newSL, tp))
   {
      PrintFormat("PlanExecutor: SL modify failed %I64u (%d %s)", ticket, g_trade.ResultRetcode(), g_trade.ResultRetcodeDescription());
      return false;
   }
   bool buy = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
   AppendResult("modified", PlanOfComment(PositionGetString(POSITION_COMMENT)), ticket, sym, buy ? "Buy" : "Sell",
                open, 0, newSL, tp, PositionGetDouble(POSITION_VOLUME),
                ServerToSast((datetime)PositionGetInteger(POSITION_TIME)), 0, 0, 0, why);
   return true;
}

bool ClosePos(ulong ticket, const string why)
{
   if(!PositionSelectByTicket(ticket)) return false;
   string sym = PositionGetString(POSITION_SYMBOL);
   string cmt = PositionGetString(POSITION_COMMENT);
   if(!g_trade.PositionClose(ticket))
   {
      PrintFormat("PlanExecutor: close failed %I64u (%d %s)", ticket, g_trade.ResultRetcode(), g_trade.ResultRetcodeDescription());
      return false;
   }
   PrintFormat("PlanExecutor: closing %I64u %s: %s", ticket, sym, why);
   GlobalVariableSet(Gv("PE_WHY_", StringFormat("%I64u", ticket)), 1);      // reason text is added when the close deal is logged
   Sleep(200);
   return true;
}

//+------------------------------------------------------------------+
//| 15m swing for the runner trail (L8)                              |
//+------------------------------------------------------------------+
bool LastSwing(const string sym, bool wantLow, double &price)
{
   MqlRates r[];
   ArraySetAsSeries(r, true);
   int got = CopyRates(sym, PERIOD_M15, 0, 120, r);
   int n = InpSwingN;
   if(got < 2 * n + 3) return false;
   for(int s = n + 1; s < got - n; s++)      // s >= n+1: n later bars are already closed
   {
      bool ok = true;
      for(int k = 1; k <= n && ok; k++)
      {
         if(wantLow)  { if(!(r[s].low  < r[s - k].low  && r[s].low  < r[s + k].low))  ok = false; }
         else         { if(!(r[s].high > r[s - k].high && r[s].high > r[s + k].high)) ok = false; }
      }
      if(ok) { price = wantLow ? r[s].low : r[s].high; return true; }
   }
   return false;
}

//+------------------------------------------------------------------+
//| fills and closes -> results.json                                 |
//+------------------------------------------------------------------+
void LogFills()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t;
      if(!IsOurPosition(i, t)) continue;
      string g = Gv("PE_FL_", StringFormat("%I64u", t));
      if(GlobalVariableCheck(g)) continue;
      GlobalVariableSet(g, 1);
      string sym = PositionGetString(POSITION_SYMBOL), cmt = PositionGetString(POSITION_COMMENT);
      string pid = PlanOfComment(cmt);
      GlobalVariableSet(Gv("PE_DN_", pid), 1);                       // plan is done: never place it again
      bool buy = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
      AppendResult("filled", pid, t, sym, buy ? "Buy" : "Sell", PositionGetDouble(POSITION_PRICE_OPEN), 0,
                   PositionGetDouble(POSITION_SL), PositionGetDouble(POSITION_TP), PositionGetDouble(POSITION_VOLUME),
                   ServerToSast((datetime)PositionGetInteger(POSITION_TIME)), 0, 0, 0, "limit order filled (leg " + IntegerToString(LegOfComment(cmt)) + ")");
   }
}

void LogCloses()
{
   datetime to = TimeCurrent();
   if(!HistorySelect(to - 3 * 86400, to)) return;
   ulong posIds[];
   int n = HistoryDealsTotal();
   for(int i = 0; i < n; i++)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0 || HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      long e = HistoryDealGetInteger(d, DEAL_ENTRY);
      if(e != DEAL_ENTRY_OUT && e != DEAL_ENTRY_OUT_BY) continue;
      ulong pid = (ulong)HistoryDealGetInteger(d, DEAL_POSITION_ID);
      if(GlobalVariableCheck(Gv("PE_CL_", StringFormat("%I64u", pid)))) continue;
      int k = ArraySize(posIds);
      ArrayResize(posIds, k + 1);
      posIds[k] = pid;
   }
   for(int j = 0; j < ArraySize(posIds); j++)
   {
      ulong pos = posIds[j];
      if(!HistorySelectByPosition(pos)) continue;
      string sym = "", cmt = "", dir = "";
      double inPrice = 0, outPrice = 0, vol = 0, profit = 0, sl = 0, tp = 0;
      datetime inT = 0, outT = 0;
      long reason = 0;
      int m = HistoryDealsTotal();
      for(int i = 0; i < m; i++)
      {
         ulong d = HistoryDealGetTicket(i);
         long e = HistoryDealGetInteger(d, DEAL_ENTRY);
         if(e == DEAL_ENTRY_IN)
         {
            sym = HistoryDealGetString(d, DEAL_SYMBOL);
            cmt = HistoryDealGetString(d, DEAL_COMMENT);
            inPrice = HistoryDealGetDouble(d, DEAL_PRICE);
            vol = HistoryDealGetDouble(d, DEAL_VOLUME);
            inT = ServerToSast((datetime)HistoryDealGetInteger(d, DEAL_TIME));
            dir = HistoryDealGetInteger(d, DEAL_TYPE) == DEAL_TYPE_BUY ? "Buy" : "Sell";
         }
         else if(e == DEAL_ENTRY_OUT || e == DEAL_ENTRY_OUT_BY)
         {
            outPrice = HistoryDealGetDouble(d, DEAL_PRICE);
            outT = ServerToSast((datetime)HistoryDealGetInteger(d, DEAL_TIME));
            profit += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_COMMISSION) + HistoryDealGetDouble(d, DEAL_SWAP);
            reason = HistoryDealGetInteger(d, DEAL_REASON);
            sl = HistoryDealGetDouble(d, DEAL_SL);
            tp = HistoryDealGetDouble(d, DEAL_TP);
         }
      }
      string pid = PlanOfComment(cmt);
      int leg = LegOfComment(cmt);
      double risk = GlobalVariableCheck(Gv("PE_R_", pid)) ? GlobalVariableGet(Gv("PE_R_", pid)) : 0;
      double move = dir == "Buy" ? outPrice - inPrice : inPrice - outPrice;
      double rMult = risk > 0 ? move / risk : 0;
      string why = ReasonText(reason);
      string wg = Gv("PE_WHY_", StringFormat("%I64u", pos));
      if(GlobalVariableCheck(wg)) { why = "closed by EA (carry-over / L24 16:25 / protect)"; GlobalVariableDel(wg); }
      if(leg == 1 && reason == DEAL_REASON_TP) GlobalVariableSet(Gv("PE_TP1_", pid), 1);   // TP1 hit -> runner SL to entry
      AppendResult("closed", pid, pos, sym, dir, inPrice, outPrice, sl, tp, vol, inT, outT, profit, rMult, why + " (leg " + IntegerToString(leg) + ")");
      GlobalVariableSet(Gv("PE_CL_", StringFormat("%I64u", pos)), 1);
   }
}

//+------------------------------------------------------------------+
//| pending orders: cancel at expiry / removed / blackout / busy     |
//+------------------------------------------------------------------+
// true if any leg of this plan ever filled (entry deals keep the order comment)
bool PlanEverFilled(const string pid)
{
   if(!HistorySelect(TimeCurrent() - 7 * 86400, TimeCurrent() + 86400)) return true;   // unknown: do not re-arm
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(d == 0 || HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic) continue;
      if(PlanOfComment(HistoryDealGetString(d, DEAL_COMMENT)) == pid) return true;
   }
   return false;
}

bool PlanHasPosition(const string pid)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      if(PlanOfComment(PositionGetString(POSITION_COMMENT)) == pid) return true;
   }
   return false;
}

// does the selected pending order differ from the plan (direction, entry, SL or this leg's TP)?
bool OrderDiffers(const Plan &p, const string sym, int leg)
{
   int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
   double half = SymbolInfoDouble(sym, SYMBOL_POINT) / 2;
   bool buy = OrderGetInteger(ORDER_TYPE) == ORDER_TYPE_BUY_LIMIT;
   return buy != p.buy
       || MathAbs(OrderGetDouble(ORDER_PRICE_OPEN) - NormalizeDouble(p.entry, dg)) > half
       || MathAbs(OrderGetDouble(ORDER_SL) - NormalizeDouble(p.sl, dg)) > half
       || MathAbs(OrderGetDouble(ORDER_TP) - NormalizeDouble(leg == 2 ? p.tp2 : p.tp1, dg)) > half;
}

void ManagePending(datetime sast, bool blackout, bool dataOk, bool fresh)
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong t = OrderGetTicket(i);
      if(t == 0 || OrderGetInteger(ORDER_MAGIC) != InpMagic) continue;
      string sym = OrderGetString(ORDER_SYMBOL), cmt = OrderGetString(ORDER_COMMENT), pid = PlanOfComment(cmt);
      string why = "";
      bool rearm = false;
      int idx = FindPlan(pid);
      if(g_parseOk && idx < 0)                                  { why = "plan removed from plans.json"; rearm = !PlanEverFilled(pid); }
      else if(idx >= 0 && sast >= g_plans[idx].expiry)          why = "plan expired";
      else if(!dataOk)                                          { why = "data stale, orders paused"; rearm = true; }
      else if(blackout)                                         { why = "blackout 15:45-16:45 (L24)"; rearm = true; }
      else if(SymbolHasOpenPosition(sym, pid))                  { why = "another setup is open on " + sym; rearm = true; }
      else if(idx >= 0 && fresh && !PlanHasPosition(pid)        // filled plans keep their own management
              && OrderDiffers(g_plans[idx], sym, LegOfComment(cmt))) { why = "plan updated, orders replaced"; rearm = true; }
      if(why == "") continue;
      bool buy = OrderGetInteger(ORDER_TYPE) == ORDER_TYPE_BUY_LIMIT;
      double price = OrderGetDouble(ORDER_PRICE_OPEN), sl = OrderGetDouble(ORDER_SL), tp = OrderGetDouble(ORDER_TP), lot = OrderGetDouble(ORDER_VOLUME_CURRENT);
      if(g_trade.OrderDelete(t))
      {
         if(rearm) GlobalVariableDel(Gv("PE_PL_", pid));
         AppendResult("cancelled", pid, t, sym, buy ? "Buy" : "Sell", price, 0, sl, tp, lot, 0, 0, 0, 0, why);
      }
      else PrintFormat("PlanExecutor: cancel failed %I64u (%d)", t, g_trade.ResultRetcode());
   }
}

//+------------------------------------------------------------------+
//| open positions: carry-over, 16:25, BE (L28), TP1 -> BE, trail L8 |
//+------------------------------------------------------------------+
void ManagePositions(datetime sast)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t;
      if(!IsOurPosition(i, t)) continue;
      string sym = PositionGetString(POSITION_SYMBOL), cmt = PositionGetString(POSITION_COMMENT), pid = PlanOfComment(cmt);
      int leg = LegOfComment(cmt);
      bool buy = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      datetime openSast = ServerToSast((datetime)PositionGetInteger(POSITION_TIME));
      int dg = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      double lvl = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL) * pt;
      double bid = SymbolInfoDouble(sym, SYMBOL_BID), ask = SymbolInfoDouble(sym, SYMBOL_ASK);
      bool riskFree = sl > 0 && (buy ? sl >= open : sl <= open);

      // 1. close anything opened on an earlier day
      if(SastDay(openSast) < SastDay(sast)) { ClosePos(t, "opened on an earlier day"); continue; }
      // 2. 16:25 protect: close anything not risk-free (L24)
      if(InProtect(sast) && !riskFree) { ClosePos(t, "16:25 protect: not risk-free (L24)"); continue; }

      double risk = GlobalVariableCheck(Gv("PE_R_", pid)) ? GlobalVariableGet(Gv("PE_R_", pid)) : MathAbs(open - sl);
      bool tp1Hit = GlobalVariableCheck(Gv("PE_TP1_", pid));

      // 3. TP1 hit -> runner SL to entry (L8)
      if(tp1Hit && leg == 2 && !riskFree)
      {
         double target = open;
         bool valid = buy ? (target < bid - lvl) : (target > ask + lvl);
         if(valid) { ModifySL(t, target, "TP1 hit: runner SL to entry (L8)"); sl = target; riskFree = true; }
      }
      // 4. +1.5R with TP1 not hit -> SL to entry (L28)
      if(!tp1Hit && !riskFree && risk > 0)
      {
         double gain = buy ? bid - open : open - ask;
         if(gain >= InpBreakevenR * risk)
         {
            double target = open;
            bool valid = buy ? (target < bid - lvl) : (target > ask + lvl);
            if(valid) { ModifySL(t, target, "+1.5R, TP1 not hit: SL to entry (L28)"); sl = target; riskFree = true; }
         }
      }
      // 5. runner trails the last 15m higher low / lower high (L8)
      if(tp1Hit && leg == 2 && riskFree)
      {
         double sw;
         if(LastSwing(sym, buy, sw))
         {
            double target = NormalizeDouble(sw, dg);
            bool better = buy ? target > sl + pt : target < sl - pt;
            bool valid  = buy ? target < bid - lvl : target > ask + lvl;
            if(better && valid) ModifySL(t, target, buy ? "runner trail: last 15m higher low (L8)" : "runner trail: last 15m lower high (L8)");
         }
      }
   }
}

//+------------------------------------------------------------------+
//| place new plans                                                  |
//+------------------------------------------------------------------+
double NormLot(const string sym, double lot)
{
   double step = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP), mn = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
   if(step > 0) lot = MathFloor(lot / step + 1e-9) * step;
   return MathMin(mx, MathMax(mn, lot));
}

bool SendLimit(const Plan &p, int leg, double tp, double lot)
{
   string cmt = p.id + "#" + IntegerToString(leg);
   if(StringLen(cmt) > 31) cmt = StringSubstr(p.id, 0, 28) + "#" + IntegerToString(leg);
   int dg = (int)SymbolInfoInteger(p.symbol, SYMBOL_DIGITS);
   double e = NormalizeDouble(p.entry, dg), s = NormalizeDouble(p.sl, dg), t = NormalizeDouble(tp, dg);
   datetime exp = SastToServer(p.expiry);
   bool ok = p.buy ? g_trade.BuyLimit(lot, e, p.symbol, s, t, ORDER_TIME_SPECIFIED, exp, cmt)
                   : g_trade.SellLimit(lot, e, p.symbol, s, t, ORDER_TIME_SPECIFIED, exp, cmt);
   if(!ok && g_trade.ResultRetcode() == TRADE_RETCODE_INVALID_EXPIRATION)
      ok = p.buy ? g_trade.BuyLimit(lot, e, p.symbol, s, t, ORDER_TIME_GTC, 0, cmt)
                 : g_trade.SellLimit(lot, e, p.symbol, s, t, ORDER_TIME_GTC, 0, cmt);   // EA cancels at expiry itself
   if(!ok) PrintFormat("PlanExecutor: %s leg %d rejected (%d %s)", p.id, leg, g_trade.ResultRetcode(), g_trade.ResultRetcodeDescription());
   return ok;
}

void MarkDone(const Plan &p, const string why)
{
   GlobalVariableSet(Gv("PE_DN_", p.id), 1);
   AppendResult("skipped", p.id, 0, p.symbol, p.buy ? "Buy" : "Sell", p.entry, 0, p.sl, p.tp1, p.lot, 0, 0, 0, 0, why);
}

// true if a pending order or open position with our magic already exists for this plan id
bool PlanHasOrderOrPos(const string pid)
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong t = OrderGetTicket(i);
      if(t == 0 || OrderGetInteger(ORDER_MAGIC) != InpMagic) continue;
      if(PlanOfComment(OrderGetString(ORDER_COMMENT)) == pid) return true;
   }
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      if(PlanOfComment(PositionGetString(POSITION_COMMENT)) == pid) return true;
   }
   return false;
}

// changes when Claude re-arms a plan (new version, direction, levels or expiry)
double Fingerprint(const Plan &p)
{
   string s = StringFormat("%d|%d|%.5f|%.5f|%.5f|%.5f|%I64d", p.version, (int)p.buy, p.entry, p.sl, p.tp1, p.tp2, (long)p.expiry);
   long h = 0;
   for(int i = 0; i < StringLen(s); i++) h = (h * 31 + StringGetCharacter(s, i)) % 2147483647;
   return (double)h;
}

void PlaceNew(datetime sast)
{
   for(int i = 0; i < ArraySize(g_plans); i++)
   {
      Plan p = g_plans[i];
      string fpG = Gv("PE_FP_", p.id);
      double fp = Fingerprint(p);
      bool done = GlobalVariableCheck(Gv("PE_DN_", p.id));
      if(done || GlobalVariableCheck(Gv("PE_PL_", p.id)))
      {
         // done/placed before: only a re-armed plan that never filled may go again (no stored levels: done ones only)
         bool changed = GlobalVariableCheck(fpG) ? GlobalVariableGet(fpG) != fp : done;
         if(!changed || PlanHasOrderOrPos(p.id) || PlanEverFilled(p.id))
         {
            if(!GlobalVariableCheck(fpG)) GlobalVariableSet(fpG, fp);
            continue;
         }
         GlobalVariableDel(Gv("PE_DN_", p.id));
         GlobalVariableDel(Gv("PE_PL_", p.id));
         GlobalVariableDel(Gv("PE_ER_", p.id));
         PrintFormat("PlanExecutor: %s re-armed, placeable again", p.id);
      }
      GlobalVariableSet(fpG, fp);
      if(PlanHasOrderOrPos(p.id))                                   // restart safety: never re-place a live plan
      {
         GlobalVariableSet(Gv("PE_PL_", p.id), 1);
         continue;
      }
      if(sast >= p.expiry) continue;
      if(!SymbolSelect(p.symbol, true)) continue;
      if(SymbolHasOpenPosition(p.symbol)) continue;                 // max 1 open setup per index
      int dg = (int)SymbolInfoInteger(p.symbol, SYMBOL_DIGITS);
      double pt = SymbolInfoDouble(p.symbol, SYMBOL_POINT);
      double lvl = SymbolInfoInteger(p.symbol, SYMBOL_TRADE_STOPS_LEVEL) * pt;
      double bid = SymbolInfoDouble(p.symbol, SYMBOL_BID), ask = SymbolInfoDouble(p.symbol, SYMBOL_ASK);
      if(bid <= 0 || ask <= 0) continue;
      bool levelsOk = p.buy ? (p.sl < p.entry && p.entry < p.tp1 && p.tp1 <= p.tp2)
                            : (p.sl > p.entry && p.entry > p.tp1 && p.tp1 >= p.tp2);
      if(!levelsOk) { MarkDone(p, "bad levels (SL/entry/TP order)"); continue; }
      bool priceOk = p.buy ? (p.entry <= ask - lvl) : (p.entry >= bid + lvl);
      if(!priceOk) { MarkDone(p, StringFormat("entry %s already through the market (bid %s ask %s)", DoubleToString(p.entry, dg), DoubleToString(bid, dg), DoubleToString(ask, dg))); continue; }

      double lot = NormLot(p.symbol, p.lot > 0 ? p.lot : InpDefaultLot);
      string errG = Gv("PE_ER_", p.id);
      int errs = GlobalVariableCheck(errG) ? (int)GlobalVariableGet(errG) : 0;
      if(errs >= 3) { MarkDone(p, "order rejected 3 times, giving up"); continue; }

      bool ok1 = SendLimit(p, 1, p.tp1, lot);
      ulong t1 = g_trade.ResultOrder();
      bool ok2 = ok1 && SendLimit(p, 2, p.tp2, lot);
      ulong t2 = g_trade.ResultOrder();
      if(ok1 && ok2)
      {
         GlobalVariableSet(Gv("PE_PL_", p.id), 1);
         GlobalVariableSet(Gv("PE_R_", p.id), MathAbs(p.entry - p.sl));
         string d = p.buy ? "Buy" : "Sell";
         AppendResult("placed", p.id, t1, p.symbol, d, p.entry, 0, p.sl, p.tp1, lot, 0, 0, 0, 0, "limit order leg 1 -> TP1");
         AppendResult("placed", p.id, t2, p.symbol, d, p.entry, 0, p.sl, p.tp2, lot, 0, 0, 0, 0, "limit order leg 2 -> TP2 (runner)");
      }
      else
      {
         if(ok1) g_trade.OrderDelete(t1);                         // leg 2 failed: take leg 1 back
         GlobalVariableSet(errG, errs + 1);
      }
   }
}

//+------------------------------------------------------------------+
int OnInit()
{
   long mode = AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(mode != ACCOUNT_TRADE_MODE_DEMO)
   {
      string msg = "PlanExecutor: REFUSING TO RUN. This account is not a DEMO account (trade mode " + IntegerToString((int)mode) + "). Demo only.";
      Print(msg);
      Alert(msg);
      return INIT_FAILED;
   }
   g_plansFile = InpFolder + "\\plans.json";
   g_resFile   = InpFolder + "\\results.json";
   FolderCreate(InpFolder);
   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetDeviationInPoints(20);
   EventSetTimer(MathMax(1, InpPollSeconds));
   PrintFormat("PlanExecutor: started (DEMO, magic %d). Reading MQL5\\Files\\%s every %d s. Now %s SAST.",
               InpMagic, g_plansFile, InpPollSeconds, FmtSast(SastNow()));
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { EventKillTimer(); }

void OnTimer()
{
   // re-check demo mode every cycle (account can be switched while attached)
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO) { Comment("PlanExecutor: NOT DEMO - stopped"); return; }

   datetime sast = SastNow();
   bool blackout = InBlackout(sast);
   g_parseOk = LoadPlans();

   bool fresh = false;
   if(g_parseOk)
   {
      datetime mod = (datetime)FileGetInteger(g_plansFile, FILE_MODIFY_DATE);     // PC clock = SAST
      long ageMin = (long)(TimeLocal() - mod) / 60;
      fresh = ageMin <= InpMaxFileAgeMin;
      if(fresh != g_lastFresh)
      {
         PrintFormat("PlanExecutor: plans.json is %s (age %d min, limit %d) - %s", fresh ? "fresh" : "STALE", (int)ageMin, InpMaxFileAgeMin,
                     fresh ? "new orders allowed" : "no new orders");
         g_lastFresh = fresh;
      }
   }

   // heartbeat.txt is rewritten by CandleExport each M5 bar (PC clock = SAST)
   bool dataOk = false;
   string hbFile = InpFolder + "\\heartbeat.txt";
   if(FileIsExist(hbFile))
   {
      long hbAge = (long)(TimeLocal() - (datetime)FileGetInteger(hbFile, FILE_MODIFY_DATE)) / 60;
      dataOk = hbAge <= InpMaxHeartbeatMin;
   }
   if(dataOk != g_lastDataOk)
   {
      Print(dataOk ? "PlanExecutor: data fresh again, orders resumed" : "PlanExecutor: data stale, orders paused");
      g_lastDataOk = dataOk;
   }

   ManagePending(sast, blackout, dataOk, fresh);
   LogFills();
   LogCloses();
   ManagePositions(sast);
   if(g_parseOk && fresh && !blackout && dataOk) PlaceNew(sast);

   Comment("PlanExecutor (DEMO, magic ", InpMagic, ")  SAST ", FmtSast(sast), "\nplans: ", ArraySize(g_plans),
           g_parseOk ? "" : "  (plans.json unreadable)", fresh ? "" : "  (stale: no new orders)", dataOk ? "" : "  DATA STALE: orders paused", blackout ? "  BLACKOUT" : "");
}
//+------------------------------------------------------------------+
