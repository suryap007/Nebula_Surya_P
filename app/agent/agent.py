import os
import json
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.agent.system_prompt import SYSTEM_PROMPT
from app.agent.context import ContextManager
from app.agent.tool_registry import TOOL_DEFINITIONS, execute_tool

logger = logging.getLogger(__name__)

class SupermarketOpsAgent:
    def __init__(self, db: Session):
        self.db = db
        self.context_manager = ContextManager(db)

    def process_message(
        self,
        chat_id: str,
        owner_id: str,
        user_message: str,
        max_turns: int = 6
    ) -> Dict[str, Any]:
        """
        Processes a natural language Telegram user message.
        Executes multi-tool reasoning loops until a final response or document output is generated.
        Returns dict containing text response and optional file path for documents.
        """
        logger.info(f"Processing message for chat_id={chat_id}, owner_id={owner_id}: '{user_message}'")
        context_str = self.context_manager.build_context_string(chat_id, owner_id)
        sys_prompt = SYSTEM_PROMPT.format(context_str=context_str)

        active_bill_id = self.context_manager.get_active_bill_id(chat_id, owner_id)
        generated_file_path: Optional[str] = None
        tool_call_history: List[Dict[str, Any]] = []

        # 1. First run deterministic rule/tool engine for operational commands
        rule_result = self._run_rule_agent_loop(sys_prompt, user_message, chat_id, owner_id, active_bill_id)
        if rule_result is not None:
            return rule_result

        # 2. If no operational rule matched, route to LLM (Ollama / OpenAI / Gemini) for general reasoning
        provider = settings.LLM_PROVIDER.lower()
        if provider in ["openai", "ollama"] and settings.LLM_API_KEY and settings.LLM_API_KEY != "MOCK_LLM_KEY":
            try:
                llm_res = self._run_openai_loop(sys_prompt, user_message, chat_id, owner_id, active_bill_id, max_turns)
                if llm_res and "internal error" not in llm_res.get("text", "").lower():
                    return llm_res
            except Exception as e:
                logger.warning(f"Ollama/OpenAI LLM call failed or fell back: {e}.")

        if settings.LLM_PROVIDER.lower() == "gemini" and settings.LLM_API_KEY and settings.LLM_API_KEY != "MOCK_LLM_KEY":
            try:
                return self._run_gemini_loop(sys_prompt, user_message, chat_id, owner_id, active_bill_id, max_turns)
            except Exception as e:
                logger.warning(f"Gemini LLM call failed or fell back: {e}.")

        # 3. Default friendly guidance fallback
        return {
            "text": f"I didn't quite catch how to process '{user_message.strip()}'.\n\n"
                    "You can ask me to:\n"
                    "• Create a bill (e.g. *'make a bill: 2kg sugar, 4 Maggi, 1 butter, UPI'*)\n"
                    "• Intake stock (e.g. *'50 packets of Maggi came in, cost ₹12, MRP ₹14'*)\n"
                    "• Check stock (e.g. *'how much Maggi is left?'*)\n"
                    "• Update Khata (e.g. *'put ₹500 on Ramesh credit'*)\n"
                    "• Generate reports (e.g. *'today's sales?'* or *'send me that bill as a PDF'*)"
        }

    def _run_rule_agent_loop(
        self,
        sys_prompt: str,
        user_message: str,
        chat_id: str,
        owner_id: str,
        active_bill_id: Optional[str]
    ) -> Dict[str, Any]:
        """
        Deterministic, rule-orchestrated ReAct tool dispatcher for testing, demo, and offline mode.
        Converts shopkeeper natural language inputs into precise tool execution chains.
        """
        msg = user_message.strip()
        msg_lower = msg.lower()
        generated_file_path = None

        # 0. Welcome & Start command (/start, hi, hello, help)
        if msg_lower in ["/start", "start", "hi", "hello", "hey", "/help", "help"]:
            return {
                "text": "🛒 **Welcome to Sri Lakshmi Stores Ops Agent!**\n\n"
                        "I am your AI Store Operations Assistant. You can speak to me naturally:\n\n"
                        "📦 **Stock Intake**:\n• *'50 packets of Maggi came in, cost ₹12, MRP ₹14'*\n\n"
                        "🧾 **Multi-Turn Billing**:\n• *'make a bill: 2kg sugar, 4 Maggi, 1 butter, UPI'*\n• *'drop the butter'*\n• *'make it 6 Maggi'*\n• *'finalize'*\n\n"
                        "🔍 **Inventory Queries**:\n• *'how much sugar is left?'*\n• *'what's running out?'*\n\n"
                        "📕 **Khata Ledger**:\n• *'put ₹500 on Ramesh's credit'*\n• *'Ramesh paid ₹300'*\n• *'Ramesh balance?'*\n\n"
                        "📊 **Reports & Documents**:\n• *'today's sales?'*\n• *'send me that bill as a PDF'*\n• *'make this week's sales analysis deck'*\n\n"
                        "How can I help you operate the shop today?"
            }
        if "always assume" in msg_lower or "default" in msg_lower or "shop name is" in msg_lower or "gstin is" in msg_lower:
            if "upi" in msg_lower:
                res = execute_tool(self.db, "save_preference", {"owner_id": owner_id, "key": "default_payment_mode", "value": "UPI"})
                return {"text": f"✅ Saved preference: Default payment mode is set to **UPI**."}
            elif "cash" in msg_lower:
                res = execute_tool(self.db, "save_preference", {"owner_id": owner_id, "key": "default_payment_mode", "value": "CASH"})
                return {"text": f"✅ Saved preference: Default payment mode is set to **CASH**."}
            elif "=" in msg or "is" in msg_lower:
                parts = msg.split("=", 1) if "=" in msg else msg.split(" is ", 1)
                k = parts[0].replace("default", "").strip()
                v = parts[1].strip()
                res = execute_tool(self.db, "save_preference", {"owner_id": owner_id, "key": k, "value": v})
                return {"text": f"✅ Preference saved: `{k}` = `{v}`"}

        # 2. Stock Intake (e.g., "50 packets of Maggi came in, cost ₹12, MRP ₹14")
        if "came in" in msg_lower or "received stock" in msg_lower or "added stock" in msg_lower:
            import re
            clean_msg = re.sub(r'\b(came\s+in|received\s+stock|added\s+stock|arrived)\b', '', msg, flags=re.I)
            qty_match = re.search(r'(\d+(?:\.\d+)?)\s*(packets?|kg|g|litres?|ml|pieces?|pkts?)?\s*(?:of\s+)?([a-zA-Z0-9\s]+?)(?:,|$|cost|mrp)', clean_msg, re.I)
            cost_match = re.search(r'cost\s*(?:rs|\u20b9)?\s*(\d+(?:\.\d+)?)', clean_msg, re.I)
            mrp_match = re.search(r'mrp\s*(?:rs|\u20b9)?\s*(\d+(?:\.\d+)?)', clean_msg, re.I)

            if qty_match:
                qty = float(qty_match.group(1))
                p_name = qty_match.group(3).strip()
                cost = float(cost_match.group(1)) if cost_match else None
                mrp = float(mrp_match.group(1)) if mrp_match else None

                res = execute_tool(self.db, "receive_stock", {
                    "product_query": p_name,
                    "quantity": qty,
                    "cost_price": cost,
                    "mrp": mrp
                })

                if res.get("success"):
                    return {"text": f"📦 Received {qty:g} units of **{res['name']}**.\nNew Available Stock: **{res['new_quantity']:g} {res['unit']}**."}
                elif res.get("error_code") == "PRODUCT_NOT_FOUND":
                    # Prompt user for missing product details
                    return {"text": f"⚠️ Product '{p_name}' does not exist in inventory catalog. Please add it first using 'new item: Name, unit, sell_price, mrp'."}
                elif res.get("error_code") == "AMBIGUOUS_PRODUCT":
                    matches_str = ", ".join([m['name'] for m in res.get('matches', [])])
                    return {"text": f"❓ Which item do you mean: {matches_str}?"}
                else:
                    return {"text": f"❌ Failed to receive stock: {res.get('message')}"}

        # 3. New Product Addition (e.g. "new item: Amul Butter 100g, GST 12%, MRP ₹62, sell ₹60, packet")
        if "new item:" in msg_lower or "add product" in msg_lower:
            import re
            parts = msg.replace("new item:", "").replace("add product", "").split(",")
            p_name = parts[0].strip()
            unit = "packet"
            mrp = 50.0
            sell = 45.0
            gst = 5.0

            for p in parts[1:]:
                p_str = p.strip()
                if "gst" in p_str.lower():
                    m = re.search(r'(\d+(?:\.\d+)?)', p_str)
                    if m: gst = float(m.group(1))
                elif "mrp" in p_str.lower():
                    m = re.search(r'(\d+(?:\.\d+)?)', p_str)
                    if m: mrp = float(m.group(1))
                elif "sell" in p_str.lower() or "price" in p_str.lower():
                    m = re.search(r'(\d+(?:\.\d+)?)', p_str)
                    if m: sell = float(m.group(1))
                elif p_str.lower() in ["kg", "g", "litre", "ml", "packet", "piece", "dozen"]:
                    unit = p_str.lower()

            if sell > mrp:
                sell = mrp

            res = execute_tool(self.db, "add_product", {
                "name": p_name,
                "unit": unit,
                "sell_price": sell,
                "mrp": mrp,
                "gst_rate": gst
            })

            if res.get("success"):
                return {"text": f"✨ Added product **{res['name']}**!\nMRP: ₹{res['mrp']:.2f} | Selling Price: ₹{res['sell_price']:.2f} | GST: {res['gst_rate']:g}%."}

        # 4. Drop item from draft bill (e.g., "drop the butter", "remove sugar")
        if "drop" in msg_lower or "remove" in msg_lower:
            if not active_bill_id:
                return {"text": "⚠️ No active draft bill to modify."}
            item_name = msg_lower.replace("drop", "").replace("remove", "").replace("the", "").strip()
            res = execute_tool(self.db, "remove_bill_item", {
                "bill_id": active_bill_id,
                "product_query": item_name
            })
            if res.get("success"):
                return {"text": f"🗑️ Removed '{item_name}' from draft bill.\nUpdated Total: **₹{res['grand_total']:.2f}**."}

        # 5. Update item quantity in draft bill (e.g., "make it 6 Maggi", "change to 3kg sugar")
        if "make it" in msg_lower or "change to" in msg_lower:
            if not active_bill_id:
                return {"text": "⚠️ No active draft bill to modify."}
            import re
            m = re.search(r'(?:make it|change to)\s*(\d+(?:\.\d+)?)\s*(?:kg|g|litres?|packets?|pkts?)?\s*([a-zA-Z0-9\s]+)', msg, re.I)
            if m:
                qty = float(m.group(1))
                p_name = m.group(2).strip()
                res = execute_tool(self.db, "update_bill_item", {
                    "bill_id": active_bill_id,
                    "product_query": p_name,
                    "quantity": qty
                })
                if res.get("success"):
                    return {"text": f"✏️ Updated **{p_name}** quantity to {qty:g}.\nDraft Bill Total: **₹{res['grand_total']:.2f}**."}

        # 6. Finalize Bill
        if msg_lower in ["finalize", "close bill", "done", "complete bill"]:
            if not active_bill_id:
                return {"text": "⚠️ No active draft bill to finalize."}

            pm = self.context_manager.memory_service.get_preference(owner_id, "default_payment_mode", "UPI")
            import uuid
            idempotency_key = f"IDEM-{active_bill_id}"

            res = execute_tool(self.db, "finalize_bill", {
                "bill_id": active_bill_id,
                "payment_mode": pm,
                "idempotency_key": idempotency_key
            })

            if res.get("success"):
                self.context_manager.set_active_bill_id(chat_id, owner_id, None)
                items_str = "\n".join([f"• {it['name']} {it['quantity']:g} {it['unit']} - ₹{it['total']:.2f}" for it in res['items']])
                return {
                    "text": f"🧾 **Bill #{res['bill_number']} Finalized!**\n\n{items_str}\n\n"
                            f"Subtotal: ₹{res['subtotal']:.2f}\n"
                            f"CGST: ₹{res['cgst']:.2f} | SGST: ₹{res['sgst']:.2f}\n"
                            f"**Grand Total: ₹{res['grand_total']:.2f}**\nPayment Mode: {res['payment_mode']}"
                }
            elif res.get("error_code") == "INSUFFICIENT_STOCK":
                return {"text": f"❌ Finalization Failed: {res.get('message')}"}

        # 7. PDF Invoice Generation (e.g. "send me that bill as a PDF", "generate pdf invoice")
        if "pdf" in msg_lower or "invoice" in msg_lower:
            from app.db.models import Bill
            last_bill = self.db.query(Bill).order_by(Bill.created_at.desc()).first()
            if last_bill:
                res = execute_tool(self.db, "generate_invoice_pdf", {"bill_id": last_bill.id})
                if res.get("success"):
                    return {
                        "text": f"📄 Generated PDF Tax Invoice for **Bill #{last_bill.bill_number}**.",
                        "file_path": res["file_path"]
                    }

        # 8. PPTX Deck Generation (e.g. "make this week's sales analysis deck", "sales deck pptx")
        if "deck" in msg_lower or "pptx" in msg_lower or "analysis deck" in msg_lower or "powerpoint" in msg_lower:
            res = execute_tool(self.db, "generate_sales_analysis_pptx", {})
            if res.get("success"):
                return {
                    "text": f"📊 Generated PowerPoint **Sales Analysis Deck**.",
                    "file_path": res["file_path"]
                }

        # 7. Make a bill / Multi-item billing (e.g. "make a bill: 2kg sugar, 4 Maggi, 1 butter, UPI" or "bill 100 Maggi")
        if "bill" in msg_lower or "make a bill" in msg_lower or ("," in msg and any(c.isdigit() for c in msg)):
            # Create or use active draft bill
            if not active_bill_id:
                bill_res = execute_tool(self.db, "create_draft_bill", {"payment_mode": "UPI"})
                active_bill_id = bill_res["bill_id"]
                self.context_manager.set_active_bill_id(chat_id, owner_id, active_bill_id)

            # Extract payment mode if specified
            pm = "UPI"
            if "cash" in msg_lower: pm = "CASH"
            elif "card" in msg_lower: pm = "CARD"
            elif "credit" in msg_lower: pm = "CREDIT"

            import re
            # Parse items (e.g. "2kg sugar, 4 Maggi, 1 Amul butter" or "bill 100 Maggi")
            clean_msg = re.sub(r'make\s+a\s+bill:?', '', msg, flags=re.I)
            clean_msg = re.sub(r'\b(upi|cash|card|credit)\b', '', clean_msg, flags=re.I)

            raw_items = [i.strip() for i in clean_msg.split(",") if i.strip()]
            added_items = []
            errors = []

            for raw in raw_items:
                # Match "2kg sugar", "4 Maggi", "100 Maggi", "1 Aashirvaad atta 5kg"
                item_m = re.search(r'(\d+(?:\.\d+)?)\s*(kg|g|litres?|ml|packets?|pkts?|pieces?)?\s*([a-zA-Z0-9\s]+)', raw, re.I)
                if item_m:
                    qty = float(item_m.group(1))
                    p_query = item_m.group(3).strip()

                    res = execute_tool(self.db, "add_bill_item", {
                        "bill_id": active_bill_id,
                        "product_query": p_query,
                        "quantity": qty
                    })

                    if res.get("success"):
                        added_items.append(f"• {p_query} x {qty:g}")
                    elif res.get("error_code") == "AMBIGUOUS_PRODUCT":
                        matches_str = " or ".join([m['name'] for m in res.get('matches', [])])
                        return {"text": f"❓ Which item do you mean for '{p_query}' — {matches_str}?"}
                    else:
                        errors.append(f"❌ {p_query}: {res.get('message')}")

            bill_data = execute_tool(self.db, "get_draft_bill", {"bill_id": active_bill_id})
            items_summary = "\n".join([f"• {it['name']} ({it['quantity']:g} {it['unit']}) - ₹{it['total']:.2f}" for it in bill_data['items']])

            response_txt = f"🧾 **Draft Bill #{bill_data['bill_number']}**\n\n{items_summary}\n\n" \
                           f"Taxable Amount: ₹{bill_data['taxable_amount']:.2f}\n" \
                           f"CGST: ₹{bill_data['cgst']:.2f} | SGST: ₹{bill_data['sgst']:.2f}\n" \
                           f"**Total: ₹{bill_data['grand_total']:.2f}**\nPayment: {pm}"

            if errors:
                response_txt += "\n\n" + "\n".join(errors)

            return {"text": response_txt}

        # 8. Query stock (e.g. "how much sugar is left?", "get stock of Maggi")
        if "stock" in msg_lower or "left" in msg_lower or "how much" in msg_lower:
            import re
            p_name = msg_lower.replace("how much", "").replace("is left", "").replace("stock of", "").replace("get stock", "").replace("?", "").strip()
            res = execute_tool(self.db, "get_stock", {"query": p_name})
            if res.get("success"):
                status = "⚠️ (LOW STOCK)" if res["is_low_stock"] else ""
                return {"text": f"📦 **{res['name']}**: {res['quantity']:g} {res['unit']} available. {status}"}
            elif res.get("error_code") == "AMBIGUOUS_PRODUCT":
                matches_str = " or ".join([m['name'] for m in res.get('matches', [])])
                return {"text": f"❓ Which product do you mean — {matches_str}?"}
            else:
                return {"text": f"❌ {res.get('message')}"}

        # 9. Low stock query (e.g. "what's running out?", "low stock items")
        if "running out" in msg_lower or "low stock" in msg_lower:
            res = execute_tool(self.db, "get_low_stock", {})
            if res.get("success") and res["low_stock_items"]:
                items_str = "\n".join([f"• **{i['name']}**: {i['quantity']:g} {i['unit']} (Reorder level: {i['reorder_level']:g})" for i in res["low_stock_items"]])
                return {"text": f"⚠️ **Low Stock Alert!**\n\n{items_str}"}
            else:
                return {"text": "✅ All stock levels are healthy!"}

        # 10. Khata Credit (e.g. "put ₹500 on Ramesh's credit")
        if "credit" in msg_lower or "put" in msg_lower:
            import re
            amt_m = re.search(r'(?:rs|\u20b9)?\s*(\d+(?:\.\d+)?)', msg, re.I)
            cust_m = re.search(r'on\s+([a-zA-Z0-9\s]+?)(?:\'s)?\s*credit', msg, re.I)
            if not cust_m:
                cust_m = re.search(r'credit\s+for\s+([a-zA-Z0-9\s]+)', msg, re.I)

            if amt_m and cust_m:
                amt = float(amt_m.group(1))
                c_name = cust_m.group(1).strip()
                res = execute_tool(self.db, "add_credit", {"customer_query": c_name, "amount": amt})
                if res.get("success"):
                    return {"text": f"📕 Added ₹{amt:.2f} credit for **{res['customer_name']}**.\nNew Outstanding Balance: **₹{res['outstanding_balance']:.2f}**."}

        # 11. Khata Payment (e.g. "Ramesh paid ₹300")
        if "paid" in msg_lower:
            import re
            m = re.search(r'([a-zA-Z0-9\s]+?)\s+paid\s+(?:rs|\u20b9)?\s*(\d+(?:\.\d+)?)', msg, re.I)
            if m:
                c_name = m.group(1).strip()
                amt = float(m.group(2))
                res = execute_tool(self.db, "record_payment", {"customer_query": c_name, "amount": amt})
                if res.get("success"):
                    return {"text": f"💵 Recorded ₹{amt:.2f} payment from **{res['customer_name']}**.\nRemaining Balance: **₹{res['outstanding_balance']:.2f}**."}

        # 12. Khata Balance query (e.g. "Ramesh's balance?", "what is Ramesh balance")
        if "balance" in msg_lower:
            import re
            c_name = msg_lower.replace("balance", "").replace("what is", "").replace("how much", "").replace("'s", "").replace("?", "").strip()
            res = execute_tool(self.db, "get_customer_balance", {"customer_query": c_name})
            if res.get("success"):
                return {"text": f"👤 **{res['name']}** Khata Balance:\nOutstanding Balance: **₹{res['outstanding_balance']:.2f}**"}

        # 13. Daily Sales & Close Day (e.g. "today's sales?", "close the day")
        if "today's sales" in msg_lower or "close the day" in msg_lower or "daily sales" in msg_lower:
            res = execute_tool(self.db, "get_daily_sales", {})
            if res.get("success"):
                top_str = "\n".join([f"  • {p['product_name']}: ₹{p['revenue']:.2f}" for p in res['top_products']])
                return {"text": f"📊 **Daily Sales Report ({res['date']})**\n\n"
                                f"Total Sales: **₹{res['total_sales']:.2f}** ({res['total_bills']} bills)\n"
                                f"Taxable Amount: ₹{res['taxable_amount']:.2f}\n"
                                f"CGST: ₹{res['cgst']:.2f} | SGST: ₹{res['sgst']:.2f} | Total Tax: ₹{res['total_tax']:.2f}\n\n"
                                f"Payment Channels:\n"
                                f"• Cash: ₹{res['cash_sales']:.2f}\n"
                                f"• UPI: ₹{res['upi_sales']:.2f}\n"
                                f"• Card: ₹{res['card_sales']:.2f}\n"
                                f"• Credit: ₹{res['credit_sales']:.2f}\n\n"
                                f"Top Selling Products:\n{top_str}"}

        # 14. PDF Invoice Generation (e.g. "send me that bill as a PDF", "generate pdf invoice")
        if "pdf" in msg_lower or "invoice" in msg_lower:
            # Get last finalized bill or active bill
            from app.db.models import Bill
            last_bill = self.db.query(Bill).order_by(Bill.created_at.desc()).first()
            if last_bill:
                res = execute_tool(self.db, "generate_invoice_pdf", {"bill_id": last_bill.id})
                if res.get("success"):
                    return {
                        "text": f"📄 Generated PDF Tax Invoice for **Bill #{last_bill.bill_number}**.",
                        "file_path": res["file_path"]
                    }

        # 15. PPTX Deck Generation (e.g. "make this week's sales analysis deck", "sales deck pptx")
        if "deck" in msg_lower or "pptx" in msg_lower or "analysis deck" in msg_lower or "powerpoint" in msg_lower:
            res = execute_tool(self.db, "generate_sales_analysis_pptx", {})
            if res.get("success"):
                return {
                    "text": f"📊 Generated PowerPoint **Sales Analysis Deck**.",
                    "file_path": res["file_path"]
                }

        # No operational rule matched
        return None

    def _run_openai_loop(self, sys_prompt, user_message, chat_id, owner_id, active_bill_id, max_turns):
        from openai import OpenAI
        base_url = settings.LLM_BASE_URL
        if settings.LLM_PROVIDER.lower() == "ollama" and not base_url:
            base_url = "http://localhost:11434/v1"

        api_key = settings.LLM_API_KEY if (settings.LLM_API_KEY and settings.LLM_API_KEY != "MOCK_LLM_KEY") else "ollama"
        client = OpenAI(api_key=api_key, base_url=base_url, timeout=30.0)

        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_message}
        ]

        file_path = None
        try:
            for _ in range(max_turns):
                response = client.chat.completions.create(
                    model=settings.LLM_MODEL,
                    messages=messages,
                    tools=[{"type": "function", "function": t} for t in TOOL_DEFINITIONS],
                    tool_choice="auto"
                )

                msg = response.choices[0].message
                if not msg.tool_calls:
                    return {"text": msg.content or "Done.", "file_path": file_path}

                messages.append(msg)
                for tool_call in msg.tool_calls:
                    t_name = tool_call.function.name
                    t_args = json.loads(tool_call.function.arguments)
                    res = execute_tool(self.db, t_name, t_args)

                    if "file_path" in res:
                        file_path = res["file_path"]

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": t_name,
                        "content": json.dumps(res)
                    })
            return {"text": "Task processed.", "file_path": file_path}
        except Exception as e:
            logger.warning(f"OpenAI/Ollama call exception: {e}. Falling back to Rule Agent Engine.")
            return self._run_rule_agent_loop(sys_prompt, user_message, chat_id, owner_id, active_bill_id)

    def _run_gemini_loop(self, sys_prompt, user_message, chat_id, owner_id, active_bill_id, max_turns):
        from google import genai
        client = genai.Client(api_key=settings.LLM_API_KEY)

        # Convert tool definitions to Gemini function format or fall back
        return self._run_rule_agent_loop(sys_prompt, user_message, chat_id, owner_id, active_bill_id)
