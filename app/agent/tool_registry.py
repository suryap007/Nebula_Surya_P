from typing import Dict, Any, List, Callable
from sqlalchemy.orm import Session

from app.tools.inventory_tools import (
    add_product_tool, receive_stock_tool, get_product_tool, search_products_tool,
    get_stock_tool, get_low_stock_tool, adjust_stock_tool
)
from app.tools.billing_tools import (
    create_draft_bill_tool, get_draft_bill_tool, add_bill_item_tool, remove_bill_item_tool,
    update_bill_item_tool, calculate_bill_tool, finalize_bill_tool
)
from app.tools.khata_tools import (
    create_customer_tool, search_customer_tool, add_credit_tool, record_payment_tool,
    get_customer_balance_tool, get_customer_ledger_tool
)
from app.tools.analytics_tools import (
    get_daily_sales_tool, get_weekly_sales_tool, get_top_products_tool,
    get_payment_breakdown_tool, get_tax_summary_tool, get_stock_health_tool
)
from app.tools.document_tools import (
    generate_invoice_pdf_tool, generate_sales_analysis_pptx_tool
)
from app.tools.memory_tools import (
    save_preference_tool, get_preference_tool, list_preferences_tool
)

TOOL_DEFINITIONS = [
    {
        "name": "receive_stock",
        "description": "Receives stock intake when new stock arrives (e.g., '50 packets of Maggi came in, cost ₹12, MRP ₹14').",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string", "description": "Product name or SKU"},
                "quantity": {"type": "number", "description": "Quantity received"},
                "cost_price": {"type": "number", "description": "Cost price per unit in INR (optional)"},
                "mrp": {"type": "number", "description": "MRP per unit in INR (optional)"}
            },
            "required": ["product_query", "quantity"]
        }
    },
    {
        "name": "add_product",
        "description": "Adds a brand new product to the shop inventory catalog.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Product name (e.g. Amul Butter 100g)"},
                "unit": {"type": "string", "description": "Unit (kg, g, litre, ml, packet, dozen, piece)"},
                "sell_price": {"type": "number", "description": "Selling price in INR"},
                "mrp": {"type": "number", "description": "MRP in INR"},
                "gst_rate": {"type": "number", "description": "GST percentage rate (e.g. 5, 12, 18)"},
                "hsn_code": {"type": "string", "description": "HSN code (optional)"},
                "brand": {"type": "string", "description": "Brand name (optional)"},
                "quantity": {"type": "number", "description": "Initial stock quantity (default 0)"}
            },
            "required": ["name", "unit", "sell_price", "mrp"]
        }
    },
    {
        "name": "get_stock",
        "description": "Gets current available stock quantity for a product.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Product name or SKU (e.g. sugar, Maggi)"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "get_low_stock",
        "description": "Checks which items are running low on stock.",
        "parameters": {"type": "object", "properties": {}}
    },
    {
        "name": "search_products",
        "description": "Searches inventory catalog by keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search term"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "create_draft_bill",
        "description": "Creates a new empty draft bill.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Customer ID if linked to credit/customer"},
                "payment_mode": {"type": "string", "description": "Payment mode: UPI, Cash, Card, Credit"}
            }
        }
    },
    {
        "name": "add_bill_item",
        "description": "Adds an item and quantity to a draft bill.",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Active bill ID"},
                "product_query": {"type": "string", "description": "Product name/query"},
                "quantity": {"type": "number", "description": "Quantity to add"}
            },
            "required": ["bill_id", "product_query", "quantity"]
        }
    },
    {
        "name": "remove_bill_item",
        "description": "Removes an item from a draft bill (e.g., 'drop the butter').",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Active bill ID"},
                "product_query": {"type": "string", "description": "Product name/query to remove"}
            },
            "required": ["bill_id", "product_query"]
        }
    },
    {
        "name": "update_bill_item",
        "description": "Updates item quantity in draft bill (e.g., 'make it 6 Maggi').",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Active bill ID"},
                "product_query": {"type": "string", "description": "Product name/query"},
                "quantity": {"type": "number", "description": "New quantity"}
            },
            "required": ["bill_id", "product_query", "quantity"]
        }
    },
    {
        "name": "get_draft_bill",
        "description": "Gets current items and totals of a draft bill.",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Bill ID"}
            },
            "required": ["bill_id"]
        }
    },
    {
        "name": "finalize_bill",
        "description": "Finalizes bill, checks stock, deducts stock, and completes payment.",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Bill ID to finalize"},
                "payment_mode": {"type": "string", "description": "Payment mode: UPI, Cash, Card, Credit"},
                "idempotency_key": {"type": "string", "description": "Unique key to prevent duplicate finalizations"}
            },
            "required": ["bill_id"]
        }
    },
    {
        "name": "add_credit",
        "description": "Puts an amount on customer khata credit ledger (e.g. 'put ₹500 on Ramesh credit').",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_query": {"type": "string", "description": "Customer name or phone"},
                "amount": {"type": "number", "description": "Credit amount in INR"},
                "reference": {"type": "string", "description": "Reference or note"}
            },
            "required": ["customer_query", "amount"]
        }
    },
    {
        "name": "record_payment",
        "description": "Records a khata payment received from a customer (e.g. 'Ramesh paid ₹300').",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_query": {"type": "string", "description": "Customer name or phone"},
                "amount": {"type": "number", "description": "Payment amount received in INR"}
            },
            "required": ["customer_query", "amount"]
        }
    },
    {
        "name": "get_customer_balance",
        "description": "Gets current outstanding khata balance for a customer.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_query": {"type": "string", "description": "Customer name or phone"}
            },
            "required": ["customer_query"]
        }
    },
    {
        "name": "get_daily_sales",
        "description": "Gets sales summary for today or a specific date.",
        "parameters": {
            "type": "object",
            "properties": {
                "date_str": {"type": "string", "description": "YYYY-MM-DD (optional, default today)"}
            }
        }
    },
    {
        "name": "generate_invoice_pdf",
        "description": "Generates a PDF invoice file for a bill.",
        "parameters": {
            "type": "object",
            "properties": {
                "bill_id": {"type": "string", "description": "Bill ID"}
            },
            "required": ["bill_id"]
        }
    },
    {
        "name": "generate_sales_analysis_pptx",
        "description": "Generates a PowerPoint sales analysis presentation deck.",
        "parameters": {
            "type": "object",
            "properties": {
                "start_date_str": {"type": "string", "description": "Start date YYYY-MM-DD (optional)"},
                "end_date_str": {"type": "string", "description": "End date YYYY-MM-DD (optional)"}
            }
        }
    },
    {
        "name": "save_preference",
        "description": "Saves an owner preference permanently (e.g., 'always assume UPI unless I say cash').",
        "parameters": {
            "type": "object",
            "properties": {
                "owner_id": {"type": "string", "description": "Owner ID"},
                "key": {"type": "string", "description": "Preference key (e.g. default_payment_mode, default_atta)"},
                "value": {"type": "string", "description": "Preference value"}
            },
            "required": ["owner_id", "key", "value"]
        }
    },
    {
        "name": "list_preferences",
        "description": "Lists all saved owner preferences.",
        "parameters": {
            "type": "object",
            "properties": {
                "owner_id": {"type": "string", "description": "Owner ID"}
            },
            "required": ["owner_id"]
        }
    }
]

TOOL_FUNCTION_MAP = {
    "add_product": add_product_tool,
    "receive_stock": receive_stock_tool,
    "get_product": get_product_tool,
    "search_products": search_products_tool,
    "get_stock": get_stock_tool,
    "get_low_stock": get_low_stock_tool,
    "adjust_stock": adjust_stock_tool,
    "create_draft_bill": create_draft_bill_tool,
    "get_draft_bill": get_draft_bill_tool,
    "add_bill_item": add_bill_item_tool,
    "remove_bill_item": remove_bill_item_tool,
    "update_bill_item": update_bill_item_tool,
    "calculate_bill": calculate_bill_tool,
    "finalize_bill": finalize_bill_tool,
    "create_customer": create_customer_tool,
    "search_customer": search_customer_tool,
    "add_credit": add_credit_tool,
    "record_payment": record_payment_tool,
    "get_customer_balance": get_customer_balance_tool,
    "get_customer_ledger": get_customer_ledger_tool,
    "get_daily_sales": get_daily_sales_tool,
    "get_weekly_sales": get_weekly_sales_tool,
    "get_top_products": get_top_products_tool,
    "get_payment_breakdown": get_payment_breakdown_tool,
    "get_tax_summary": get_tax_summary_tool,
    "get_stock_health": get_stock_health_tool,
    "generate_invoice_pdf": generate_invoice_pdf_tool,
    "generate_sales_analysis_pptx": generate_sales_analysis_pptx_tool,
    "save_preference": save_preference_tool,
    "get_preference": get_preference_tool,
    "list_preferences": list_preferences_tool
}

def execute_tool(db: Session, tool_name: str, tool_args: Dict[str, Any]) -> Dict[str, Any]:
    if tool_name not in TOOL_FUNCTION_MAP:
        return {"success": False, "error_code": "UNKNOWN_TOOL", "message": f"Tool '{tool_name}' is not registered."}
    fn = TOOL_FUNCTION_MAP[tool_name]
    return fn(db, **tool_args)
