//+------------------------------------------------------------------+
//|                                               ChartReadEA_v3.mq5 |
//|  v2: codes the setups that actually win in the manual test.      |
//|  Attach one copy per symbol on an M5 chart.                      |
//|                                                                  |
//|  Setups (each zone traded once):                                 |
//|   1. H1   - 1H swing zones in the 1H trend direction (Lesson 23) |
//|   2. FLIP - broken 15m swing high/low retested from the other    |
//|             side (flip zones, I7/I13, continuation)              |
//|   3. NY   - day range (09:00-15:45 SAST) broken on a 15m close,  |
//|             first retest after 16:45 (Lessons 20/21/24)          |
//|  Entry only on a 5m REJECTION candle at the zone's near edge.    |
//|  15m trend must not be against the trade (Lesson 18).            |
//|  Optional confirm symbol: skip if the other index's 15m trend    |
//|  is against the trade (Lessons 17/21).                           |
//|  2 positions: TP1 = 2R, runner to next swing (3-6R), BE at TP1.  |
//|  Time: entries 09:00-20:30, blackouts 15:00-16:45 and 20:45-21:15|
//|  (US data + NY open + FOMC). 16:25 close if not risk-free.       |
//|  Max 4 setups and 2 losing setups per day. CSV journal.          |
//+------------------------------------------------------------------+
#property copyright "Azhar / Claude chart-read test"
#property version   "3.00"

#include <Trade\Trade.mqh>
CTrade trade;

//--- size
input double LotPerPosition     = 0.05;   // lots per position (2 per setup)
input long   Magic              = 2614;
input string ConfirmSymbol      = "";     // e.g. "US30m" on the USTECm chart (empty = off)

//--- time (SAST)
input int    ServerToSAST_Hours = 2;      // Exness server = UTC -> 2
input int    StartHHMM          = 900;
input int    LastEntryHHMM      = 2030;
input int    Black1StartHHMM    = 1500;   // US data 15:30 + NY open (Lesson 24)
input int    Black1EndHHMM      = 1645;
input int    Black2StartHHMM    = 2045;   // FOMC / late news
input int    Black2EndHHMM      = 2115;
input int    NYProtectHHMM      = 1625;
input int    CloseAllHHMM       = 2245;
input int    RangeEndHHMM       = 1545;   // day range used for the NY setup

//--- setups on/off
input bool   UseH1Zones         = true;
input bool   UseFlipZones       = true;
input bool   UseNYBreakout      = true;
input int    FlipStartHHMM      = 1200;   // v3: morning flips lost (-$66 on 33 trades, Sep-Dec)

//--- structure
input int    H1SwingStrength    = 3;
input int    M15SwingStrength   = 3;
input int    H1Lookback         = 120;    // H1 bars
input int    M15Lookback        = 192;    // 15m bars (~2 days)
input int    MaxZonesPerType    = 3;

//--- risk (index points)
input double MinZoneWidth       = 15;
input double SLBufferPts        = 10;
input double MinSLPts           = 25;
input double MaxSLPts           = 90;
input double TP1_R              = 2.0;
input double MinTP2_R           = 3.0;
input double MaxTP2_R           = 6.0;
input double RejectWickFrac     = 0.40;
input int    MaxSetupsPerDay    = 4;
input int    MaxLossesPerDay    = 2;
input bool   NYProtect          = true;

//--- types
struct Swing { double price; double body; datetime t; int idx; };
struct Zone  { bool sell; double nearE; double farE; datetime id; int kind; };

//--- state
datetime lastM5Bar = 0;
datetime usedIds[];
int      usedKinds[];
int      curDay = -1, setupsToday = 0, lossesToday = 0;
double   setupPnL = 0;
string   csvName;

//+------------------------------------------------------------------+
int OnInit()
{
   trade.SetExpertMagicNumber(Magic);
   csvName = "ChartReadEA_v3_" + _Symbol + ".csv";
   int h = FileOpen(csvName, FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(h != INVALID_HANDLE)
   {
      if(FileSize(h) == 0)
         FileWrite(h, "time_sast","symbol","setup","dir","entry","sl","tp1","tp2","zone_near","zone_far","event","price","profit");
      FileClose(h);
   }
   if(ConfirmSymbol != "") SymbolSelect(ConfirmSymbol, true);
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
int SastHHMM(datetime t) { MqlDateTime d; TimeToStruct(t + ServerToSAST_Hours*3600, d); return d.hour*100 + d.min; }
int SastDay(datetime t)  { MqlDateTime d; TimeToStruct(t + ServerToSAST_Hours*3600, d); return d.year*1000 + d.day_of_year; }
string KindName(int k)   { return k == 1 ? "H1" : k == 2 ? "FLIP" : "NY"; }

void Log(string setup, string dir, double e, double sl, double t1, double t2, double zn, double zf,
         string ev, double price, double profit)
{
   int h = FileOpen(csvName, FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(h == INVALID_HANDLE) return;
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent() + ServerToSAST_Hours*3600, TIME_DATE|TIME_MINUTES),
             _Symbol, setup, dir, e, sl, t1, t2, zn, zf, ev, price, profit);
   FileClose(h);
}

//+------------------------------------------------------------------+
//| Confirmed swings, most recent first                               |
//+------------------------------------------------------------------+
int GetSwings(string sym, ENUM_TIMEFRAMES tf, int strength, int lookback, bool high, Swing &out[], int maxN)
{
   ArrayResize(out, 0);
   MqlRates r[]; ArraySetAsSeries(r, true);
   int got = CopyRates(sym, tf, 0, lookback + strength + 2, r);
   if(got < strength*2 + 3) return 0;
   int n = 0;
   for(int i = strength + 1; i < got - strength && n < maxN; i++)
   {
      bool ok = true;
      for(int k = 1; k <= strength; k++)
      {
         if(high) { if(r[i].high <= r[i-k].high || r[i].high < r[i+k].high) { ok = false; break; } }
         else     { if(r[i].low  >= r[i-k].low  || r[i].low  > r[i+k].low ) { ok = false; break; } }
      }
      if(!ok) continue;
      ArrayResize(out, n+1);
      out[n].price = high ? r[i].high : r[i].low;
      out[n].body  = high ? MathMax(r[i].open, r[i].close) : MathMin(r[i].open, r[i].close);
      out[n].t     = r[i].time;
      out[n].idx   = i;
      n++;
   }
   return n;
}

// +1 up (HH+HL), -1 down (LH+LL), 0 none
int Trend(string sym, ENUM_TIMEFRAMES tf, int strength, int lookback)
{
   Swing hs[], ls[];
   if(GetSwings(sym, tf, strength, lookback, true, hs, 2) < 2) return 0;
   if(GetSwings(sym, tf, strength, lookback, false, ls, 2) < 2) return 0;
   if(hs[0].price > hs[1].price && ls[0].price > ls[1].price) return 1;
   if(hs[0].price < hs[1].price && ls[0].price < ls[1].price) return -1;
   return 0;
}

bool IsUsed(datetime id, int kind)
{
   for(int i = 0; i < ArraySize(usedIds); i++) if(usedIds[i] == id && usedKinds[i] == kind) return true;
   return false;
}
void MarkUsed(datetime id, int kind)
{
   int n = ArraySize(usedIds);
   if(n >= 200) { ArrayRemove(usedIds, 0, 50); ArrayRemove(usedKinds, 0, 50); n = ArraySize(usedIds); }
   ArrayResize(usedIds, n+1); ArrayResize(usedKinds, n+1);
   usedIds[n] = id; usedKinds[n] = kind;
}

void AddZone(Zone &zs[], bool sell, double nearE, double farE, datetime id, int kind)
{
   if(IsUsed(id, kind)) return;
   if(sell) farE = MathMax(farE, nearE + MinZoneWidth);
   else     farE = MathMin(farE, nearE - MinZoneWidth);
   int n = ArraySize(zs); ArrayResize(zs, n+1);
   zs[n].sell = sell; zs[n].nearE = nearE; zs[n].farE = farE; zs[n].id = id; zs[n].kind = kind;
}

//+------------------------------------------------------------------+
//| Build today's candidate zones                                     |
//+------------------------------------------------------------------+
void BuildZones(int dir, int hhmm, Zone &zs[])
{
   ArrayResize(zs, 0);
   double px = iClose(_Symbol, PERIOD_M5, 1);

   //--- 1. H1 zones in the H1 trend direction
   if(UseH1Zones && dir != 0)
   {
      Swing s[];
      int n = GetSwings(_Symbol, PERIOD_H1, H1SwingStrength, H1Lookback, dir < 0, s, MaxZonesPerType*2);
      int added = 0;
      for(int i = 0; i < n && added < MaxZonesPerType; i++)
      {
         if(dir < 0 && s[i].price > px) { AddZone(zs, true,  s[i].body, s[i].price, s[i].t, 1); added++; }
         if(dir > 0 && s[i].price < px) { AddZone(zs, false, s[i].body, s[i].price, s[i].t, 1); added++; }
      }
   }

   //--- 2. Flip zones: broken 15m swings, retested from the other side
   if(UseFlipZones && dir != 0 && hhmm >= FlipStartHHMM)
   {
      MqlRates r[]; ArraySetAsSeries(r, true);
      int got = CopyRates(_Symbol, PERIOD_M15, 0, M15Lookback + 10, r);
      Swing s[];
      // sells: swing LOWS that a later 15m candle closed below
      int n = GetSwings(_Symbol, PERIOD_M15, M15SwingStrength, M15Lookback, dir > 0, s, 12);
      int added = 0;
      for(int i = 0; i < n && added < MaxZonesPerType && got > 0; i++)
      {
         bool broken = false;
         for(int j = s[i].idx - 1; j >= 1; j--)
         {
            if(dir < 0 && r[j].close < s[i].price) { broken = true; break; }
            if(dir > 0 && r[j].close > s[i].price) { broken = true; break; }
         }
         if(!broken) continue;
         if(dir < 0 && px < s[i].price) { AddZone(zs, true,  s[i].price, s[i].body, s[i].t, 2); added++; }
         if(dir > 0 && px > s[i].price) { AddZone(zs, false, s[i].price, s[i].body, s[i].t, 2); added++; }
      }
   }

   //--- 3. NY breakout of the day range, first retest after 16:45
   if(UseNYBreakout && hhmm >= Black1EndHHMM)
   {
      MqlRates r[]; ArraySetAsSeries(r, true);
      int got = CopyRates(_Symbol, PERIOD_M5, 0, 200, r);
      int today = SastDay(TimeCurrent());
      double hi = -DBL_MAX, lo = DBL_MAX; datetime dayId = 0;
      for(int i = 1; i < got; i++)
      {
         if(SastDay(r[i].time) != today) break;
         int t = SastHHMM(r[i].time);
         if(t >= StartHHMM && t < RangeEndHHMM) { hi = MathMax(hi, r[i].high); lo = MathMin(lo, r[i].low); dayId = r[i].time; }
      }
      if(dayId != 0)
      {
         MqlRates q[]; ArraySetAsSeries(q, true);
         int g = CopyRates(_Symbol, PERIOD_M15, 1, 40, q);
         bool upBreak = false, dnBreak = false;
         for(int i = 0; i < g; i++)
         {
            if(SastDay(q[i].time) != today) break;
            if(SastHHMM(q[i].time) < RangeEndHHMM) break;
            if(q[i].close > hi) upBreak = true;
            if(q[i].close < lo) dnBreak = true;
         }
         if(dnBreak && !upBreak) AddZone(zs, true,  lo, lo + MinZoneWidth, dayId, 3);
         if(upBreak && !dnBreak) AddZone(zs, false, hi, hi - MinZoneWidth, dayId, 3);
      }
   }
}

// next swing beyond entry for the runner (I15)
double RunnerTarget(bool sell, double entry, double minDist)
{
   double best = 0;
   ENUM_TIMEFRAMES tfs[2] = {PERIOD_M15, PERIOD_H1};
   for(int t = 0; t < 2; t++)
   {
      Swing s[];
      int n = GetSwings(_Symbol, tfs[t], t == 0 ? M15SwingStrength : H1SwingStrength,
                        t == 0 ? M15Lookback : H1Lookback, !sell, s, 10);
      for(int i = 0; i < n; i++)
      {
         double d = sell ? entry - s[i].price : s[i].price - entry;
         if(d < minDist) continue;
         if(best == 0 || d < (sell ? entry - best : best - entry)) best = s[i].price;
      }
   }
   return best;
}

//+------------------------------------------------------------------+
int CountMine(int &riskFree)
{
   int n = 0; riskFree = 0;
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      n++;
      double op = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      long type = PositionGetInteger(POSITION_TYPE);
      if((type == POSITION_TYPE_BUY && sl >= op) || (type == POSITION_TYPE_SELL && sl > 0 && sl <= op)) riskFree++;
   }
   return n;
}

void CloseMine(string why)
{
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      trade.PositionClose(tk);
      Log("", "", 0,0,0,0,0,0, why, PositionGetDouble(POSITION_PRICE_CURRENT), 0);
   }
}

bool OpenedEarlierDay()   // v3 fix: v2 held a runner overnight (26-27 Nov)
{
   int today = SastDay(TimeCurrent());
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(!PositionSelectByTicket(tk)) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
      if(SastDay((datetime)PositionGetInteger(POSITION_TIME)) != today) return true;
   }
   return false;
}

void NewDayCheck()
{
   int d = SastDay(TimeCurrent());
   if(d != curDay) { curDay = d; setupsToday = 0; lossesToday = 0; }
}

//+------------------------------------------------------------------+
void OnTradeTransaction(const MqlTradeTransaction &tx, const MqlTradeRequest &rq, const MqlTradeResult &rs)
{
   if(tx.type != TRADE_TRANSACTION_DEAL_ADD) return;
   if(!HistoryDealSelect(tx.deal)) return;
   if(HistoryDealGetString(tx.deal, DEAL_SYMBOL) != _Symbol) return;
   if(HistoryDealGetInteger(tx.deal, DEAL_MAGIC) != Magic) return;
   if(HistoryDealGetInteger(tx.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;

   double profit = HistoryDealGetDouble(tx.deal, DEAL_PROFIT);
   long   reason = HistoryDealGetInteger(tx.deal, DEAL_REASON);
   string ev = (reason == DEAL_REASON_TP) ? "TP" : (reason == DEAL_REASON_SL) ? "SL" : "CLOSE";
   Log("", "", 0,0,0,0,0,0, ev, HistoryDealGetDouble(tx.deal, DEAL_PRICE), profit);

   NewDayCheck();
   setupPnL += profit;

   if(reason == DEAL_REASON_TP)          // TP1 -> runner to break-even
   {
      for(int i = PositionsTotal()-1; i >= 0; i--)
      {
         ulong tk = PositionGetTicket(i);
         if(!PositionSelectByTicket(tk)) continue;
         if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic) continue;
         trade.PositionModify(tk, PositionGetDouble(POSITION_PRICE_OPEN), PositionGetDouble(POSITION_TP));
      }
   }

   int rf = 0;
   if(CountMine(rf) == 0)
   {
      if(setupPnL < 0) lossesToday++;
      Log("", "", 0,0,0,0,0,0, "SETUP_DONE", 0, setupPnL);
      setupPnL = 0;
   }
}

//+------------------------------------------------------------------+
void OnTick()
{
   datetime now = TimeCurrent();
   int hhmm = SastHHMM(now);
   NewDayCheck();

   int riskFree = 0;
   int open = CountMine(riskFree);

   if(open > 0 && (hhmm >= CloseAllHHMM || OpenedEarlierDay())) { CloseMine("SESSION_END"); return; }
   if(NYProtect && open > 0 && riskFree == 0 && hhmm >= NYProtectHHMM && hhmm < Black1EndHHMM)
   { CloseMine("NY_PROTECT"); return; }

   datetime bar = iTime(_Symbol, PERIOD_M5, 0);
   if(bar == lastM5Bar) return;
   lastM5Bar = bar;

   if(open > 0) return;
   if(setupsToday >= MaxSetupsPerDay || lossesToday >= MaxLossesPerDay) return;
   if(hhmm < StartHHMM || hhmm > LastEntryHHMM) return;
   if(hhmm >= Black1StartHHMM && hhmm < Black1EndHHMM) return;
   if(hhmm >= Black2StartHHMM && hhmm < Black2EndHHMM) return;

   int h1  = Trend(_Symbol, PERIOD_H1,  H1SwingStrength,  H1Lookback);
   int m15 = Trend(_Symbol, PERIOD_M15, M15SwingStrength, M15Lookback);
   int dir = (h1 != 0) ? h1 : m15;
   int other = (ConfirmSymbol != "") ? Trend(ConfirmSymbol, PERIOD_M15, M15SwingStrength, M15Lookback) : 0;

   Zone zs[];
   BuildZones(dir, hhmm, zs);
   if(ArraySize(zs) == 0) return;

   double o = iOpen(_Symbol, PERIOD_M5, 1), h = iHigh(_Symbol, PERIOD_M5, 1);
   double l = iLow(_Symbol, PERIOD_M5, 1),  c = iClose(_Symbol, PERIOD_M5, 1);
   double range = h - l; if(range <= 0) return;

   for(int i = 0; i < ArraySize(zs); i++)
   {
      bool sell = zs[i].sell;
      if(sell  && (m15 > 0 || other > 0)) continue;   // Lessons 17/18/21
      if(!sell && (m15 < 0 || other < 0)) continue;

      double ne = zs[i].nearE, fe = zs[i].farE;
      bool rej;
      if(sell) rej = (h >= ne && c < ne && h <= fe + SLBufferPts && (h - MathMax(o,c)) >= RejectWickFrac*range);
      else     rej = (l <= ne && c > ne && l >= fe - SLBufferPts && (MathMin(o,c) - l) >= RejectWickFrac*range);
      if(!rej) continue;

      double entry = sell ? SymbolInfoDouble(_Symbol, SYMBOL_BID) : SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double sl    = sell ? MathMax(fe, h) + SLBufferPts : MathMin(fe, l) - SLBufferPts;
      double risk  = MathAbs(entry - sl);
      if(risk > MaxSLPts) { MarkUsed(zs[i].id, zs[i].kind); continue; }
      if(risk < MinSLPts) { risk = MinSLPts; sl = sell ? entry + risk : entry - risk; }

      double tp1 = sell ? entry - TP1_R*risk : entry + TP1_R*risk;
      double tgt = RunnerTarget(sell, entry, MinTP2_R*risk);
      double r2  = (tgt > 0) ? MathAbs(entry - tgt)/risk : MinTP2_R;
      r2 = MathMax(MinTP2_R, MathMin(MaxTP2_R, r2));
      double tp2 = sell ? entry - r2*risk : entry + r2*risk;

      int dg = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
      sl = NormalizeDouble(sl, dg); tp1 = NormalizeDouble(tp1, dg); tp2 = NormalizeDouble(tp2, dg);

      string k = KindName(zs[i].kind);
      bool ok1, ok2;
      if(sell) { ok1 = trade.Sell(LotPerPosition, _Symbol, 0, sl, tp1, k+" TP1"); ok2 = trade.Sell(LotPerPosition, _Symbol, 0, sl, tp2, k+" runner"); }
      else     { ok1 = trade.Buy (LotPerPosition, _Symbol, 0, sl, tp1, k+" TP1"); ok2 = trade.Buy (LotPerPosition, _Symbol, 0, sl, tp2, k+" runner"); }

      if(ok1 || ok2)
      {
         MarkUsed(zs[i].id, zs[i].kind);
         setupsToday++;
         setupPnL = 0;
         Log(k, sell ? "SELL" : "BUY", entry, sl, tp1, tp2, ne, fe, "ENTRY", entry, 0);
      }
      return;   // one setup at a time
   }
}
//+------------------------------------------------------------------+
