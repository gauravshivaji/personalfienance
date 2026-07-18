import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect("finance.db", check_same_thread=False)
    cursor = conn.cursor()
    # Create transactions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            type TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            description TEXT
        )
    """)
    # Create monthly budget limits table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            category TEXT PRIMARY KEY,
            limit_amount REAL NOT NULL
        )
    """)
    conn.commit()
    return conn

conn = init_db()
cursor = conn.cursor()

# --- HELPER FUNCTIONS ---
def add_transaction(t_type, category, amount, description, date_obj):
    date_str = date_obj.strftime("%Y-%m-%d")
    cursor.execute(
        "INSERT INTO transactions (date, type, category, amount, description) VALUES (?, ?, ?, ?, ?)",
        (date_str, t_type, category, amount, description)
    )
    conn.commit()

def update_budget(category, amount):
    cursor.execute(
        "INSERT OR REPLACE INTO budgets (category, limit_amount) VALUES (?, ?)",
        (category, amount)
    )
    conn.commit()

def clear_data():
    cursor.execute("DELETE FROM transactions")
    cursor.execute("DELETE FROM budgets")
    conn.commit()

# --- STREAMLIT UI SETUP ---
st.set_page_config(page_title="Personal Finance Tracker", page_icon="💰", layout="wide")
st.title("💰 Personal Finance & Budget Tracker")

# Sidebar - Adding Data & Controls
st.sidebar.header("Add New Transaction")
t_type = st.sidebar.selectbox("Type", ["Expense", "Income"])

# Dynamically change categories based on transaction type
categories = ["Salary", "Investments", "Freelance", "Side Hustle"] if t_type == "Income" else ["Food", "Rent/Bills", "Shopping", "Transport", "Entertainment", "Miscellaneous"]
category = st.sidebar.selectbox("Category", categories)

amount = st.sidebar.number_input("Amount (₹)", min_value=0.0, step=100.0, format="%.2f")
description = st.sidebar.text_input("Description", placeholder="e.g., Monthly groceries")
date_input = st.sidebar.date_input("Date", datetime.now())

if st.sidebar.button("Save Transaction"):
    if amount > 0:
        add_transaction(t_type, category, amount, description, date_input)
        st.sidebar.success("Transaction saved successfully!")
        st.parent.rerun() if hasattr(st, "parent") else st.rerun()
    else:
        st.sidebar.warning("Amount must be greater than 0")

st.sidebar.write("---")
st.sidebar.header("Set Monthly Budgets")
b_category = st.sidebar.selectbox("Budget Category", ["Food", "Rent/Bills", "Shopping", "Transport", "Entertainment", "Miscellaneous"])
b_limit = st.sidebar.number_input("Monthly Limit (₹)", min_value=0.0, step=500.0)

if st.sidebar.button("Set Budget"):
    update_budget(b_category, b_limit)
    st.sidebar.success(f"Budget for {b_category} updated!")
    st.parent.rerun() if hasattr(st, "parent") else st.rerun()

# --- MAIN DASHBOARD INTERFACE ---

# Fetch data into DataFrames
df_trans = pd.read_sql_query("SELECT * FROM transactions", conn)
df_budgets = pd.read_sql_query("SELECT * FROM budgets", conn)

# KPI Cards Calculation
total_income = df_trans[df_trans["type"] == "Income"]["amount"].sum() if not df_trans.empty else 0.0
total_expense = df_trans[df_trans["type"] == "Expense"]["amount"].sum() if not df_trans.empty else 0.0
net_balance = total_income - total_expense

kpi1, kpi2, kpi3 = st.columns(3)
kpi1.metric("Total Income", f"₹{total_income:,.2f}")
kpi2.metric("Total Expenses", f"₹{total_expense:,.2f}", delta=f"-₹{total_expense:,.2f}", delta_color="inverse")
kpi3.metric("Net Savings / Balance", f"₹{net_balance:,.2f}", delta=f"₹{net_balance:,.2f}")

st.write("---")

col_left, col_right = st.columns([0.6, 0.4])

with col_left:
    st.subheader("📝 Recent Transactions")
    if df_trans.empty:
        st.info("No transactions logged yet. Use the sidebar to add income or expenses.")
    else:
        # Format and display DataFrame beautifully
        display_df = df_trans.copy().sort_values(by="date", ascending=False)
        display_df = display_df.drop(columns=["id"])
        st.dataframe(display_df, use_container_width=True)

with col_right:
    st.subheader("📊 Budget Breakdown vs Limits")
    if df_trans[df_trans["type"] == "Expense"].empty:
        st.info("Log some expenses to see your budget tracking analysis.")
    else:
        # Aggregate expenses per category
        expense_summary = df_trans[df_trans["type"] == "Expense"].groupby("category")["amount"].sum().reset_index()
        expense_summary.columns = ["category", "Spent"]
        
        # Merge with set budget limits
        if not df_budgets.empty:
            merged_budget = pd.merge(expense_summary, df_budgets, on="category", how="left").fillna(0)
            merged_budget.columns = ["Category", "Spent (₹)", "Limit (₹)"]
            
            # Simple calculations for visual progress warning
            def check_warning(row):
                if row["Limit (₹)"] == 0: return "No Limit Set"
                return "🚨 Over Budget!" if row["Spent (₹)"] > row["Limit (₹)"] else "✅ Safe"
                
            merged_budget["Status"] = merged_budget.apply(check_warning, axis=1)
            st.table(merged_budget)
        else:
            st.warning("No budget limits set yet. Add limits via the sidebar to track limits.")
            st.table(expense_summary.rename(columns={"category": "Category", "Spent": "Spent (₹)"}))

# Danger Zone - Reset App Option
st.write("---")
with st.expander("⚙️ Advanced Options"):
    st.warning("The action below is permanent and will completely clear your local financial records database.")
    if st.button("Clear All Financial Data"):
        clear_data()
        st.success("Database cleared!")
        st.rerun()
