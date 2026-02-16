import QuantLib as ql
from datetime import datetime

class AmericanEngine:
    """
    QuantLib wrapper for American Option Pricing (Stock Options).
    Used for precision Greeks in 0DTE.
    """
    def __init__(self, spot, strike, vol, r, div, expiry_date):
        self.date = ql.Date(expiry_date.day, expiry_date.month, expiry_date.year)
        ql.Settings.instance().evaluationDate = self.date
        
        # Market variables
        self.spot_handle = ql.QuoteHandle(ql.SimpleQuote(spot))
        self.flat_ts = ql.YieldTermStructureHandle(ql.FlatForward(self.date, r, ql.Actual365Fixed()))
        self.flat_div_ts = ql.YieldTermStructureHandle(ql.FlatForward(self.date, div, ql.Actual365Fixed()))
        self.flat_vol_ts = ql.BlackVolTermStructureHandle(ql.BlackConstantVol(self.date, ql.NullCalendar(), vol, ql.Actual365Fixed()))
        
        self.process = ql.BlackScholesMertonProcess(self.spot_handle, self.flat_div_ts, self.flat_ts, self.flat_vol_ts)

    def price(self, strike, expiry_date, option_type=ql.Option.Call):
        payoff = ql.PlainVanillaPayoff(option_type, strike)
        exercise = ql.AmericanExercise(self.date, ql.Date(expiry_date.day, expiry_date.month, expiry_date.year))
        option = ql.VanillaOption(payoff, exercise)
        
        # Use Crank-Nicolson or Binomial for American options
        engine = ql.FDAmericanEngine(self.process)
        option.setPricingEngine(engine)
        
        return {
            "npv": option.NPV(),
            "delta": option.delta(),
            "gamma": option.gamma(),
            "theta": option.thetaPerDay()
        }

# Usage logic for your 0DTE Kernel
def get_american_greeks(spot, strike, vol, expiry):
    # This would be called by logic.py when precise Greeks are needed
    engine = AmericanEngine(spot, strike, vol, 0.05, 0.01, datetime.now())
    return engine.price(strike, expiry)
