from datetime import datetime, timedelta, timezone
import unittest
from backend.app.services.genie import State, Intent, handle, excluded, explicit_limits, cart_valid, merge_constraints, Tools, GenieError

class FakeTools:
    def __init__(self): self.calls=[]
    async def call(self,name,**args):
        self.calls.append((name,args))
        if name=="place_order": return {"order_id":"test-order-id","status":"PLACED","restaurant":{"name":"Test"},"items":[],"total":228}
        if name=="view_cart": return {"items":[],"total":0}
        raise AssertionError(name)

def pending(total=228,expired=False):
    return {"confirmation_id":"fake-id","expires_at":(datetime.now(timezone.utc)+timedelta(minutes=-1 if expired else 10)).isoformat(),"requires_high_value_confirmation":total>2000,"total":total,"items":[]}

class GenieTest(unittest.IsolatedAsyncioTestCase):
    async def test_no_approval_no_order(self):
        t=FakeTools(); r=await handle(t,State(),{},"yes")
        self.assertIn("no valid",r["reply"])
        self.assertFalse(t.calls)
    async def test_single_use_in_chat(self):
        t=FakeTools();s=State(pending=pending())
        await handle(t,s,{},"yes"); await handle(t,s,{},"yes")
        self.assertEqual([x[0] for x in t.calls],["place_order"])
        self.assertFalse(t.calls[0][1]["high_value_confirmed"])
    async def test_high_value_double_confirmation(self):
        t=FakeTools();s=State(pending=pending(2300))
        r=await handle(t,s,{},"yes")
        self.assertEqual(r["confirmation"],"high_value")
        self.assertFalse(t.calls)
        await handle(t,s,{},"yes")
        self.assertTrue(t.calls[0][1]["high_value_confirmed"])
    async def test_expired(self):
        t=FakeTools();s=State(pending=pending(expired=True))
        await handle(t,s,{},"yes")
        self.assertFalse(t.calls)
    async def test_decline(self):
        t=FakeTools();s=State(pending=pending())
        await handle(t,s,{},"no");await handle(t,s,{},"yes")
        self.assertFalse(t.calls)
    async def test_intervening_message_revokes(self):
        t=FakeTools();s=State(pending=pending())
        async def planner(*args): return Intent(action="clarify")
        await handle(t,s,{},"What is this?",planner)
        await handle(t,s,{},"yes")
        self.assertFalse(t.calls)
    async def test_allergy_conflict(self):
        t=FakeTools();s=State()
        async def planner(*args): return Intent(action="order",dish="prawn curry",allergens=["shellfish"])
        r=await handle(t,s,{},"Order prawn curry, I have shellfish allergy",planner)
        self.assertIn("conflicts",r["reply"])
        self.assertFalse(t.calls)
    async def test_search_choice_preview_confirm(self):
        dish={"id":"D1642","restaurant_id":"R066","name":"Idli Sambar (Combo)","price":228,"rating":4.6,"eligible":True,"safety_violations":[],"veg_type":"veg","spice_level":0,"allergens":[],"jain_friendly":True,"eta":{"eta_minutes":27}}
        line={"dish_id":"D1642","restaurant_id":"R066","dish_name":dish["name"],"quantity":1,"unit_price":228,"line_total":228,"veg_type":"veg","spice_level":0,"allergens":[]}
        cart={"restaurant":{"name":"Dragon Hub 66"},"items":[line],"item_count":1,"subtotal":228,"delivery_fee":0,"total":228,"estimated_delivery_minutes":27,"within_default_budget":True}
        class Commerce(FakeTools):
            async def call(self,name,**args):
                if name=="place_order": return await super().call(name,**args)
                self.calls.append((name,args))
                if name=="search_restaurants": return {"restaurants":[{"id":"R066","name":"Dragon Hub 66"}]}
                if name=="get_menu": return {"orderable":True,"dishes":[dish]}
                if name=="view_cart": return {"items":[],"total":0}
                if name=="add_to_cart": return cart
                if name=="preview_order": return {**cart,**pending(),"items":[line]}
                raise AssertionError(name)
        t=Commerce();s=State()
        async def search(*args): return Intent(action="search",diet="jain",budget=300,eta=30)
        r=await handle(t,s,{"city":"Chennai"},"Find Jain food under 300 within 30 minutes",search)
        self.assertEqual(len(r["options"]),1)
        async def choose(*args): return Intent(action="choose",choice=1)
        r=await handle(t,s,{"city":"Chennai"},"Choose option 1",choose)
        self.assertEqual(r["confirmation"],"review")
        self.assertNotIn("place_order",[x[0] for x in t.calls])
        self.assertNotIn("confirmation_id",r["cart"])
        await handle(t,s,{},"yes")
        self.assertEqual(t.calls[-1][0],"place_order")
    async def test_cart_over_budget_blocks_preview(self):
        from backend.app.services.genie import make_preview
        class Over(FakeTools):
            async def call(self,name,**args):
                self.calls.append((name,args))
                return {**pending(350),"estimated_delivery_minutes":20}
        t=Over();s=State()
        r=await make_preview(t,s,Intent(budget=300))
        self.assertIsNone(s.pending)
        self.assertNotIn("confirmation",r)
    async def test_cancel_requires_explicit_word(self):
        t=FakeTools();s=State(last_order="test-order-id")
        async def planner(*args): return Intent(action="cancel_order")
        r=await handle(t,s,{},"what is my order status",planner)
        self.assertIn("explicitly",r["reply"])
        self.assertFalse(t.calls)
    async def test_sdk_v2_structured_result(self):
        from mcp.types import CallToolResult
        class Session:
            async def call_tool(self,name,arguments):
                return CallToolResult(content=[],structured_content={"total":228},is_error=False)
        t=Tools(Session())
        self.assertEqual(await t.call("view_cart"),{"total":228})
        self.assertEqual(t.trace,[{"tool":"view_cart","status":"ok"}])
    async def test_sdk_v2_tool_error(self):
        from mcp.types import CallToolResult, TextContent
        class Session:
            async def call_tool(self,name,arguments):
                return CallToolResult(content=[TextContent(type="text",text="Rejected by backend")],is_error=True)
        t=Tools(Session())
        with self.assertRaises(GenieError):
            await t.call("place_order")
        self.assertEqual(t.trace[0]["status"],"rejected")
    def test_tree_nut_alias_and_budget_after_eta(self):
        i=explicit_limits("within 30 minutes and under ₹300, no nuts",Intent())
        self.assertEqual((i.eta,i.budget),(30,300))
        self.assertTrue(excluded({"name":"Sweet","allergens":["tree_nut"]},i.allergens))
    def test_constraints(self):
        i=explicit_limits("veg under ₹300 within 30 minutes no peanuts",Intent())
        self.assertEqual((i.budget,i.eta,i.diet),(300,30,"veg"))
        self.assertIn("peanut",i.allergens)
        self.assertTrue(excluded({"name":"Groundnut chutney","allergens":[]},i.allergens))
        self.assertFalse(cart_valid({"total":301,"estimated_delivery_minutes":25,"items":[]},i))
    def test_followup_limits(self):
        a=Intent(budget=300,eta=30,allergens=["peanut"])
        b=Intent(budget=500,eta=40)
        r=merge_constraints(a,b)
        self.assertEqual((r.budget,r.eta,r.allergens),(300,30,["peanut"]))

if __name__=="__main__": unittest.main()
