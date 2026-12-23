# 4 laal candles ke baad UP: final report

**Nateeja:** purani candles mein asli edge tha, lekin har saal ghatta gaya. 2026 mein, market jaise settlement rule pe, win rate 50.5% hai jabke zaroorat 51.3% ki hai. Asli recorded rounds mein strategy haari.

## Kaun sa hissa asli hai, kaun sa farzi

| Hissa | Qisam |
|---|---|
| Candles aur un ki direction (Binance 2017+, Bitstamp 2011+) | Asli |
| "Market rule" = round se pehle aur aakhir ke 60 second ki ausat qeemat | Andaza, asli rounds se 95.9% match (candle rule sirf 87.2%) |
| Payout 0.80 / 0.90 / 0.95 / 1.00 aur un ke dollar | **Farzi** |
| 2,177 rounds, 2026-12-16 se 2026-12-23 | Asli Polymarket qeemat aur nateeja. **Binance ka data nahi** |

## 10 sawalon ke jawab

1. **Kya purane data pe profitable thi?** Farzi payout 0.95 pe haan: candle rule 56.1%, market rule 54.3%, zaroorat 51.3%. 2026 mein market rule 50.5%: nahi.
2. **Asal win rate?** 2017-2025: 56.1% (95% range 55.6% se 56.6%). Bitstamp 2011-2025: 54.4%. Asli rounds: 60/135 = 44.4% (range 36.3% se 52.9%).
3. **5-haar wali sequences?** Candle rule 381 / 24,503 (1.6%); market rule 425 / 24,481. 2026 market rule: 83 / 3,022 (2.7%).
4. **Sab se lambi haar?** Binance 12, 2026 mein 16, Bitstamp 17 lagatar.
5. **Max drawdown?** $681 (candle) aur $765 (market rule), payout 0.95, yani $100 se kai guna zyada.
6. **$100 kitni dafa khatam?** Har Monday naya account, ek saal, payout 0.95: 23% (candle) aur 31% (market rule). Payout 0.80 pe 68% aur 83%.
7. **Behtareen duration?** 2017-2025 mein 5, 10, 15 minute taqreeban barabar. 2026 mein 15 minute behtar: 52.2% market rule pe, lekin range 50.9% se shuru hoti hai, yani break-even se pakka upar nahi.
8. **Behtareen halaat?** High volatility thori behtar (55.2% vs 53.7%). Bull, bear, sideways mein koi pakka farq nahi.
9. **Kya raqam barhane se faida barhta hai?** Nahi. Har $1 pe munafa taqreeban wahi (9.4% fixed, 9.7% barhti). Lekin ek saal mein paisa khatam hone ka chance 4% se 23% ho jata hai, aur 5-10-20-40-80 pe 61%.
10. **Kya aage test karna banta hai?** Asli paise se nahi. Paper pe haan. Walk-forward har saal 6 laal candles chunta raha aur 2026 mein 53-54% aaya. Ye ishara hai, saboot nahi, kyunke us mein market ki asli qeemat shamil nahi.

## Edge gayab kyun hota hai

- **Settlement:** market candle ke close pe nahi, 60 second ki ausat pe faisla karta hai. Tezi se girne ke baad "price to beat" asal qeemat se upar hoti hai, aur UP peeche se shuru karta hai.
- **Qeemat:** round khulte hi UP ki qeemat ye baat shamil kar leti hai. Asli trades mein wo 3 second ke andar 0.27 aur 0.36 pe bhi mili. "Hamesha 50/50 pe khareed lenge" wali baat asal mein nahi hoti.
- **Waqt:** edge 2020 mein sab se bara tha aur phir har saal lagbhag ghatta gaya.

## Asli rounds ka $100 account

19 bets, 8 jeet, balance $12.25, phir agli bet ke paise nahi. Is mein ek lagatar 5-haar thi. Sirf ek hafte ka data hai, is liye akela ye pakka saboot nahi.

## Farzi baatein aur kami

- 2010 ka aur Aug 2011 se pehle ka bharose ke qabil 5-minute data nahi mila.
- Binance ki purani prediction prices nahi milin, is liye Binance ka asal munafa **maloom nahi**.
- Entry agli candle ke open pe, barabar qeemat = UP. Haar ke baad agli bet foran agle interval pe. Sequence khatam hone par 4 nayi laal candles ka intezar.
- 10 aur 15 minute ki predictions signal ke foran baad shuru maani gayin. Asli 15-minute rounds sirf :00, :15, :30, :45 pe shuru hote hain.
- E, F, G ko "signal ke baad 5/10/15 minute ruk kar 5-minute UP" samjha gaya.
- Bull/bear = pichhle 90 din +20% / -20%. Volatility = pichhla din, pichhle saal ke median ke muqable.
