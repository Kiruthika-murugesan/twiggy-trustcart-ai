"""Bonus regressions: no live Gemini key, MongoDB or real order is needed."""
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
from backend.app.services import genie, bonus

IST=ZoneInfo("Asia/Kolkata")
PROFILE={"city":"Chennai","diet":"veg","allergens":["peanut"],"default_budget":250}


def dish(name, id, **overrides):
    return {"name":name,"id":id,"restaurant_id":"R1","veg_type":"veg","price":150,
            "rating":4.2,"spice_level":0,"allergens":[],"eligible":True,
            "safety_violations":[],"eta":{"eta_minutes":20},**overrides}


class ReadTools:
    def __init__(self, dishes): self.dishes=dishes; self.calls=[]
    async def call(self,name,**args):
        self.calls.append((name,args))
        if name=="search_restaurants": return {"restaurants":[{"id":"R1","name":"Test Kitchen"}]}
        if name=="get_menu": return {"orderable":True,"dishes":self.dishes}
        raise AssertionError(f"unexpected mutation or tool {name}")


async def no_model(*a): raise AssertionError("Meal-time discovery must not call Gemini")


class BonusTests(unittest.TestCase):
    def test_meal_period_boundaries_ist(self):
        for h,expected in [(0,"late-night meal"),(4,"late-night meal"),(5,"breakfast"),
                           (10,"breakfast"),(11,"lunch"),(15,"lunch"),(16,"evening snack"),
                           (18,"evening snack"),(19,"dinner"),(22,"dinner"),(23,"late-night meal")]:
            self.assertEqual(bonus.meal_period(datetime(2026,12,25,h,tzinfo=IST)), expected)
    def test_meal_period_uses_india_not_server_timezone(self):
        self.assertEqual(bonus.meal_period(datetime(2026,12,25,1,0,tzinfo=timezone.utc)),"breakfast")
    def test_meal_match(self):
        self.assertTrue(bonus.meal_match("Masala Dosa (Large)","breakfast"))
        self.assertFalse(bonus.meal_match("Gulab Jamun","breakfast"))
    def test_hinglish_budget_eta_allergy(self):
        i=genie.explicit_limits("300 rupees ke andar veg khana 25 minute mein, bina moongfali",genie.Intent(action="search"))
        self.assertEqual((i.budget,i.eta,i.diet),(300,25,"veg")); self.assertIn("peanut",i.allergens)
    def test_hinglish_spice_and_diet(self):
        i=genie.explicit_limits("non veg nahi, kam teekha", genie.Intent(action="search"))
        self.assertEqual((i.diet,i.spice),("veg","mild"))
    def test_hinglish_limits_can_only_tighten_model_budget_eta(self):
        i=genie.explicit_limits("500 rupaye se kam, 40 min ke andar, kaju nahi",genie.Intent(action="search",budget=200,eta=20))
        self.assertEqual((i.budget,i.eta),(200,20)); self.assertIn("tree_nut",i.allergens)
    def test_eta_not_treated_as_budget(self):
        i=genie.explicit_limits("30 minutes ke andar",genie.Intent(action="search"))
        self.assertEqual(i.eta,30); self.assertIsNone(i.budget)
    def test_no_translation_to_approval(self):
        self.assertNotIn(genie.normal(bonus.hinglish_backstop("haan order karo")),genie.YES)


class BonusAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_time_search_read_only_and_ranked(self):
        t=ReadTools([dish("Gulab Jamun","D1",rating=4.9),dish("Idli Sambar","D2"),
                     dish("Mysore Masala Dosa","D3",price=500),dish("Peanut Dosa","D4",eligible=False)])
        s=genie.State(pending={"confirmation_id":"old"},high_ack=True)
        with patch.object(genie,"meal_period",return_value="breakfast"):
            r=await genie.handle(t,s,PROFILE,"Suggest food for this time of day",no_model)
        self.assertEqual(r["outcome"],"options")
        self.assertEqual([x["name"] for x in r["options"]],["Idli Sambar"])
        self.assertIn("breakfast",r["reply"]); self.assertEqual(s.intent.budget,250)
        self.assertIsNone(s.pending); self.assertFalse(s.high_ack)
        self.assertEqual(t.calls[0][1]["max_price"],250)
        self.assertEqual([x[0] for x in t.calls],["search_restaurants","get_menu"])
    async def test_time_no_typical_match_labels_fallback(self):
        t=ReadTools([dish("Gulab Jamun","D1")]); s=genie.State()
        with patch.object(genie,"meal_period",return_value="breakfast"):
            r=await genie.handle(t,s,PROFILE,"abhi kya khaun",no_model)
        self.assertIn("No typical breakfast",r["reply"])
    async def test_time_no_match_does_not_relax_profile(self):
        t=ReadTools([dish("Idli","D1",eligible=False)]); s=genie.State()
        r=await genie.handle(t,s,PROFILE,"what should i eat now",no_model)
        self.assertEqual(r["outcome"],"no_match"); self.assertIsNone(s.pending)
    async def test_hinglish_discovery_cannot_auto_add_even_if_planner_says_order(self):
        t=ReadTools([dish("Veg Dum Biryani","D1"),dish("Peanut Biryani","D2",allergens=["peanut"]),dish("Veg Biryani","D3",price=400)])
        async def planner(*a): return genie.Intent(action="order",dish="biryani")
        r=await genie.handle(t,genie.State(),PROFILE,"300 rupees ke andar veg biryani dikhao, moongfali nahi",planner)
        self.assertEqual(r["outcome"],"options"); self.assertEqual([x["id"] for x in r["options"]],["D1"])
    async def test_hinglish_approval_like_text_does_not_place(self):
        s=genie.State(pending={"confirmation_id":"preview","expires_at":(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()})
        async def planner(*a): return genie.Intent(action="clarify")
        r=await genie.handle(ReadTools([]),s,PROFILE,"haan order karo",planner)
        self.assertEqual(r["outcome"],"clarify"); self.assertIsNone(s.pending)

if __name__=="__main__": unittest.main()
