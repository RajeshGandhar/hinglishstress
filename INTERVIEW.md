# Interview notes (simple Hinglish)

## Yeh kaam kaise karta hai
Ek hi request ko hum 12 tareeke se likhte hain: English, Roman, Devanagari, mixed, bina vowels ke, voice note jaisa,
wagairah. Business ka data har baar same rehta hai. Bot kaam karta hai, phir hum dekhte hain ki end state sahi hai ya
nahi. Agar 12 mein se ek bhi version galat gaya, to woh request "inconsistent" hai.

Phir hum bot ke aage ek normaliser lagate hain. Woh "parso sava paanch bje" ko date aur "17:15" bana deta hai. Bot ka
code bilkul nahi badalta. Scripted Hinglish bot 0% se 99% consistent ho gaya.

**Sabse pehle yeh bolna:** yeh scripted bot hai, real LLM nahi. LLM abhi run nahi hua.

## Paanch sabse mushkil decisions
1. **Accuracy nahi, pairs.** Hinglish accuracy ka benchmark pehle se hai. Isliye maine same request ke versions compare
   kiye. Isse pata chalta hai ki galti likhne ke style se hui, request mushkil hone se nahi.
2. **"kal" par kya karein.** Do records match karein to poochna sahi hai. Ek match kare to kaam karna sahi hai. Dono type
   ke 40-40 cases hain, isliye "hamesha poocho" wala bot fail hota hai.
3. **Meaning badla ya nahi, kaise pakdein.** Checker final text ko wapas values mein padhta hai. Maine jaan-boojh kar 3,000
   galat rewrites banaye aur checker ne sab pakde.
4. **Statistics.** 2,251 versions matlab 2,251 alag samples nahi. Ek request ke versions saath mein pass ya fail hote hain.
   Isliye bootstrap mein poori request uthate hain. Sentence family ke hisaab se interval aur bada hota hai, woh bhi likha hai.
5. **Held-out ko haath nahi lagana.** 540 phrases normaliser se pehle commit kiye. 7 galat hain. Fix karna aasaan tha, par
   phir woh test nahi rehta. Isliye galti report mein likhi hai.

## Gyarah sawal jo pooche jayenge
1. **Isme naya kya hai?** Same request ke paired versions, end state par score, aur kal/parso ke twin cases. Hinglish tool
   calling khud naya nahi hai, aur PRIOR-ART mein yeh saaf likha hai.
2. **99% bahut accha nahi lag raha?** Haan, yeh best case hai. Vocabulary fixed hai aur rules aur normaliser ek hi author ke
   hain. Bahar ke dataset par pehli baar 43 mein se 38 dates mili thi, fix ke baad 42.
3. **Perfect bot 100% kaise?** Woh answer key padhta hai. Uska kaam sirf yeh dikhana hai ki test pass ho sakta hai.
4. **Shuru mein 0% kyun?** Ek bhi version galat to request inconsistent. Bot Devanagari padhta hi nahi. Isliye accuracy bhi
   dekho: 40.9% se 99.9%.
5. **LLM se rewrite kyun nahi karaya?** LLM chupke se meaning badal sakta hai. Code mein invariant test ho sakta hai aur result
   har baar same aata hai.
6. **Bootstrap kaise kiya?** 200 requests mein se 200 replacement ke saath uthao, saare versions saath mein, score nikalo,
   2,000 baar. Beech ka 95% interval hai.
7. **"kar do" aur "do log" mein farak kaise?** "do" se pehle kar, bhej, badal, likh jaisa verb ho to verb hai. Warna
   number 2. List chhoti hai, isliye "krwa do" abhi bhi "krwa 2" ban jata hai. Yeh README mein likha hai.
8. **Normaliser ki sabse khatarnak galti?** Do baar ek hi tarah ki. Pehle "batao" ko "beete" samajh liya tha. Phir review
   mein nikla ki "kya" ko "kiya" samajh raha tha, to README ka apna example "bhai kal 4 bje wala slot h kya" galat
   aa raha tha: kal chupke se yesterday ban gaya. Ab lagbhag 400 aam words ko chheda nahi jata, aur tense wala word tabhi guess
   hota hai jab aakhri letter mile.
9. **Strong LLM ko normaliser chahiye?** Pata nahi, run nahi kiya. Ek 2026 paper kehta hai ki fine-tuned model ko fayda nahi
   hota. Yahi agla experiment hai.
10. **Production mein kya badloge?** Real chats (permission ke saath), multi-turn, naya held-out set, aur native speaker
    ka review.
11. **Review mein kya nikla?** Doosre Claude session ne apne 45 sentences likhe. Pehli baar mein 24 sahi the. Fix ke
    baad 40 naye sentences likhe, unme 37 sahi. Woh 3 galtiyan fix nahi ki, kyunki phir woh test nahi rehta. Seekh
    yeh hai: apna benchmark pass karna aur khuli Hinglish samajhna alag cheezein hain.

## Demo mein live badalne wali teen cheezein
1. **"kal" ka state badlo.** `normalize("kal wala order kahan hai")` chalao, do dates aayengi. Phir "kal jo order kiya tha"
   likho, ek hi date bachegi.
2. **Rule todo.** `rules.py` mein `polite` rule mein "dijiye" ki jagah "mat" likho aur `python rulecheck.py` chalao. Polite
   rule turant fail hoga.
3. **Ek spelling haath se jodo.** `bots.py` mein `HinglishBot.time` ke andar `baje` ko `(?:baje|bje)` karo aur
   `python runner.py` chalao. Accuracy bas thodi si badhegi. Point yeh hai: ek-ek spelling jodne se kaam nahi chalta,
   isliye normaliser chahiye.
