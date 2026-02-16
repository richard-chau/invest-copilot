product: invest-copilot

mission: help software architects manage their stocks, options, (or other investments) just like managing their software systems. think about software system design principles. It has to be
1. able to fetch data including individual stock, option, trading volume, etc. and also for different sectors - aware of the sector shift. able to screen is a must. able to make transactions programtically - and in high concurrency. 
2. add easily-to-plug algorithms/strategy and back testing. a strategy may consist of high level stuff - value invest, short term, 0DTE, etc. a algorithm may consist of multiple stages - screening, buying, sell/exit, and etc.
3. auto scale - then software monitors it using k8s - it scales more or less when needed according to user traffic. Likewise, investing requires monitors the price - set stop order or trailing stop order - so that adjust your position according to market volume/prices when needed. treat theta as memory leak, and gamma as overwhelming traffic - when scaling enough in advance, you benefit from the traffic otherwise the system crashes. make sure you exit early so you don't lost 40% of your option valuation..
4. alert - just like when incidents happens, engineers have to be alerted. important transactions need to be notified or important decisions can be even pre-alerted.
5. take 0DTE option into account - when to buy, and sell all - automate this for busy people. Selling is hard, exit is hard, when to take profit or stop loss or set both -  bracket orders OCO. Also GTC - use it as a form of system demaen wisely.
6. allow noise as fault tolerance, 2x - 3x ATR, use it wisely. identify what's noise vs signal.
7. latency, robustness - deploy on entry - no bugs for this high-stake product..
8. Alpaca vs public.com vs tos vs moomoo api vs more. decide the right way like choosing a tech stack in software arch design.
9. anything else? many requirements are similar to quant trading, right?
