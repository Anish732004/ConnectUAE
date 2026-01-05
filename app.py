import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

# --- PAGE CONFIG ---
st.set_page_config(page_title="ConnectUAE Dashboard", layout="wide", page_icon="📶")

# --- 1. DATA LOADING & CLEANING ---
@st.cache_data
def load_data():
    # Load CSVs
    subscribers = pd.read_csv('data/subscribers.csv')
    usage = pd.read_csv('data/usage_records.csv')
    billing = pd.read_csv('data/billing.csv')
    tickets = pd.read_csv('data/tickets.csv')
    outages = pd.read_csv('data/network_outages.csv')

    # --- CLEANING STEPS [cite: 127-134] ---
    
    # Remove Duplicates
    subscribers = subscribers.drop_duplicates(subset=['subscriber_id'])
    tickets = tickets.drop_duplicates(subset=['ticket_id'])
    billing = billing.drop_duplicates(subset=['bill_id'])
    
    # Standardize Labels
    subscribers['city'] = subscribers['city'].replace({'AbuDhabi': 'Abu Dhabi', 'AD': 'Abu Dhabi'})
    subscribers['plan_type'] = subscribers['plan_type'].str.title() # Prepaid/Postpaid
    tickets['status'] = tickets['status'].str.title()
    
    # Handle Missing Values
    usage['data_usage_gb'] = usage['data_usage_gb'].fillna(0) # Impute with 0
    
    # Fix Dates
    date_cols = {'activation_date': subscribers, 'usage_date': usage, 
                 'billing_month': billing, 'ticket_date': tickets, 
                 'resolution_date': tickets, 'outage_date': outages}
    
    for col, df in date_cols.items():
        df[col] = pd.to_datetime(df[col], errors='coerce')

    # Logic: resolution_date must be >= ticket_date
    tickets = tickets[tickets['resolution_date'] >= tickets['ticket_date']]
    
    # Logic: Calculate Outage Duration if missing
    # (Assuming we reload or recalculate based on timestamps if strict adherence needed, 
    # but for simplicity filling median or calculating from start/end if available)
    outages['outage_duration_mins'] = outages['outage_duration_mins'].fillna(
        outages['outage_duration_mins'].median()
    )

    # --- FEATURE ENGINEERING ---
    # Service Tier Classification [cite: 190-195]
    subscribers['tenure_days'] = (pd.to_datetime('today') - subscribers['activation_date']).dt.days
    
    def classify_tier(row):
        if (row['plan_type'] == 'Postpaid' and row['plan_name'] == 'Unlimited') or row['tenure_days'] > 1095:
            return 'Priority 1 (Critical)'
        elif (row['plan_type'] == 'Postpaid' and row['plan_name'] == 'Premium') or row['tenure_days'] > 365:
            return 'Priority 2 (High)'
        elif row['plan_type'] == 'Postpaid':
            return 'Priority 3 (Standard)'
        else:
            return 'Priority 4 (Basic)'
            
    subscribers['service_tier'] = subscribers.apply(classify_tier, axis=1)
    
    # Ticket Resolution Time (Hours)
    tickets['resolution_hours'] = (tickets['resolution_date'] - tickets['ticket_date']).dt.total_seconds() / 3600

    return subscribers, usage, billing, tickets, outages

# Load Data
try:
    subs_df, usage_df, bill_df, tickets_df, out_df = load_data()
except FileNotFoundError:
    st.warning("Data files not found. Generating data... This may take a moment.")
    try:
        import data_generator
        data_generator.generate_data()
        st.success("Data generated successfully!")
        # Reload data
        subs_df, usage_df, bill_df, tickets_df, out_df = load_data()
    except Exception as e:
        st.error(f"Failed to generate data: {e}")
        st.stop()

# --- 1. GLOBAL DATE FILTER ---
# Kept global as it sets the context for the entire dashboard period
min_date = tickets_df['ticket_date'].min()
max_date = tickets_df['ticket_date'].max()
date_range = st.sidebar.date_input("Date Range", [min_date, max_date])

# Filter datasets by DATE ONLY first
# Subscribers don't have a specific "date" for filtering unless we use activation, but usually we filter subs based on transactions in the period.
# For simplicity, we keep all subs or filter those active in period? Let's keep all subs as base.
date_filtered_bill = bill_df[
    (bill_df['billing_month'] >= pd.to_datetime(date_range[0])) &
    (bill_df['billing_month'] <= pd.to_datetime(date_range[1]))
]
date_filtered_tickets = tickets_df[
    (tickets_df['ticket_date'] >= pd.to_datetime(date_range[0])) &
    (tickets_df['ticket_date'] <= pd.to_datetime(date_range[1]))
]
# Only subs involved in transactions or just all subs? We pass all subs to views to allow them to filter.
# But "View Toggle" is the main navigation.
view_mode = st.sidebar.radio("Select View", ["Executive View", "Manager View"])

# --- VIEW 1: EXECUTIVE VIEW ---
if view_mode == "Executive View":
    st.title("📊 Executive Revenue & Health Dashboard")

    # --- LOCAL FILTERS ---
    with st.expander("Show Filters", expanded=True):
        col_f1, col_f2 = st.columns(2)
        with col_f1:
            cities_sel = st.multiselect("Filter by City", options=subs_df['city'].unique(), default=subs_df['city'].unique())
        with col_f2:
            plans_sel = st.multiselect("Filter by Plan", options=subs_df['plan_type'].unique(), default=subs_df['plan_type'].unique())

    # Apply Local Filters
    exec_subs = subs_df[
        (subs_df['city'].isin(cities_sel)) & 
        (subs_df['plan_type'].isin(plans_sel))
    ]
    exec_sub_ids = exec_subs['subscriber_id'].unique()
    
    # Filter Bills/Tickets for KPIs
    exec_bill = date_filtered_bill[date_filtered_bill['subscriber_id'].isin(exec_sub_ids)]
    
    # --- KPIs ---
    total_rev = exec_bill['bill_amount'].sum()
    active_subs_count = exec_subs[exec_subs['status'] == 'Active'].shape[0]
    # Avoid division by zero
    arpu = total_rev / active_subs_count if active_subs_count > 0 else 0
    
    start_subs = exec_subs.shape[0]
    retention = (active_subs_count / start_subs * 100) if start_subs > 0 else 0
    
    overdue = exec_bill[exec_bill['payment_status'] == 'Overdue']['bill_amount'].sum()
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue (AED)", f"{total_rev:,.2f}")
    col2.metric("ARPU (AED)", f"{arpu:,.2f}")
    col3.metric("Retention Ratio", f"{retention:.1f}%")
    col4.metric("Overdue Revenue", f"{overdue:,.2f}")
    
    st.markdown("---")
    
    # --- CHARTS ---
    # For visualizations, users often want to see the BREAKDOWN even if they filtered. 
    # But if they filtered to "Dubai", showing "Abudhabi" in charts is confusing.
    # So we strictly use exec_bill (the filtered dataset).

    c1, c2 = st.columns(2)
    
    with c1:
        # Line Chart: Monthly ARPU Trend
        exec_bill['month_str'] = exec_bill['billing_month'].dt.strftime('%Y-%m')
        monthly_rev = exec_bill.groupby('month_str')['bill_amount'].sum().reset_index()
        monthly_rev['ARPU'] = monthly_rev['bill_amount'] / active_subs_count if active_subs_count > 0 else 0
        
        fig_arpu = px.line(monthly_rev, x='month_str', y='ARPU', title="Monthly ARPU Trend (AED)", markers=True)
        st.plotly_chart(fig_arpu, use_container_width=True)
        
    with c2:
        # Stacked Bar: Revenue by Plan Type
        bill_sub_merge = exec_bill.merge(exec_subs[['subscriber_id', 'plan_type']], on='subscriber_id')
        rev_by_plan = bill_sub_merge.groupby(['month_str', 'plan_type'])['bill_amount'].sum().reset_index()
        
        fig_stack = px.bar(rev_by_plan, x='month_str', y='bill_amount', color='plan_type', 
                           title="Revenue by Plan Type", barmode='stack')
        st.plotly_chart(fig_stack, use_container_width=True)

    c3, c4 = st.columns(2)
    
    with c3:
        # Horizontal Bar: Revenue by City
        # Check if multiple cities are selected, otherwise this chart is boring (1 bar)
        if len(cities_sel) > 1:
            bill_city_merge = exec_bill.merge(exec_subs[['subscriber_id', 'city']], on='subscriber_id')
            rev_city = bill_city_merge.groupby('city')['bill_amount'].sum().reset_index().sort_values(by='bill_amount', ascending=True)
            fig_city = px.bar(rev_city, x='bill_amount', y='city', orientation='h', title="Revenue by City")
            st.plotly_chart(fig_city, use_container_width=True)
        else:
            st.info("Select multiple cities to view comparison.")
            max_rev_city = cities_sel[0] if cities_sel else "N/A"
        
    with c4:
        # Pie Chart: Payment Status
        pay_stat = exec_bill.groupby('payment_status')['bill_amount'].sum().reset_index()
        fig_pie = px.pie(pay_stat, values='bill_amount', names='payment_status', title="Payment Status Distribution")
        st.plotly_chart(fig_pie, use_container_width=True)
        
    # --- INSIGHTS ---
    if len(cities_sel) > 1:
        max_rev_city = rev_city.iloc[-1]['city'] if not rev_city.empty else "N/A"

    postpaid_share = rev_by_plan[rev_by_plan['plan_type']=='Postpaid']['bill_amount'].sum() / total_rev * 100 if total_rev > 0 else 0
    
    st.info(f"**💡 Automated Insights:** ARPU is currently AED {arpu:.2f}. Postpaid plans contribute {postpaid_share:.1f}% of total revenue. "
            f"monitor the AED {overdue:,.2f} currently overdue.")

# --- VIEW 2: MANAGER VIEW ---
elif view_mode == "Manager View":
    st.title("🛠 Operational Service & Network Dashboard")
    
    # --- LOCAL FILTERS ---
    # Managers might want to filter by Status or Priority, but we'll stick to Date (Global) + City (Comparison req)
    
    # Merge tickets with all subs first to get City/Zone data
    # (We don't apply global city filter here because one of the reqs is to show comparison by city)
    tickets_merged = date_filtered_tickets.merge(subs_df[['subscriber_id', 'city', 'zone', 'service_tier']], on='subscriber_id', how='left')
    
    # KPI Calculations (Global for the date range)
    total_tickets = len(tickets_merged)
    resolved_tickets = tickets_merged[tickets_merged['status'] == 'Resolved']
    
    if not resolved_tickets.empty:
        sla_met = resolved_tickets[resolved_tickets['resolution_hours'] <= resolved_tickets['sla_target_hours']]
        sla_rate = (len(sla_met) / len(resolved_tickets)) * 100
        avg_res_time = resolved_tickets['resolution_hours'].mean()
    else:
        sla_rate = 0
        avg_res_time = 0
        
    backlog = tickets_merged[tickets_merged['status'].isin(['Open', 'In Progress', 'Escalated'])].shape[0]
    total_outage_mins = out_df['outage_duration_mins'].sum() # Outages are not linked to subs/tickets directly here
    
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("SLA Compliance Rate", f"{sla_rate:.1f}%")
    m2.metric("Ticket Backlog", f"{backlog}")
    m3.metric("Avg Resolution (Hrs)", f"{avg_res_time:.1f}")
    m4.metric("Total Outage Mins", f"{total_outage_mins:,.0f}")
    
    st.markdown("---")
    
    # --- CHARTS ---
    r1, r2 = st.columns(2)
    
    with r1:
        # Line Chart: Daily Ticket Volume
        daily_vol = tickets_merged.groupby('ticket_date').size().reset_index(name='count')
        fig_vol = px.line(daily_vol, x='ticket_date', y='count', title="Daily Ticket Volume")
        st.plotly_chart(fig_vol, use_container_width=True)
        
    with r2:
        # REVISED: Ticket Backlog by City with Zone Drill-down
        backlog_df = tickets_merged[tickets_merged['status'].isin(['Open', 'In Progress', 'Escalated'])]
        
        # 1. Backlog by City
        # Use dropna=False to see if we have tickets with missing city info (failed merge)
        city_backlog = backlog_df['city'].value_counts(dropna=False).reset_index()
        city_backlog.columns = ['city', 'count']
        
        # Handle NaN/None in city column for cleaner visualization or debugging
        city_backlog['city'] = city_backlog['city'].fillna('Unknown')
        
        if not city_backlog.empty:
            fig_city_bk = px.bar(city_backlog, x='city', y='count', title="Ticket Backlog by City", color='city')
            st.plotly_chart(fig_city_bk, use_container_width=True)
            
            # 2. Drill Down: Select City to see Zones
            st.write("Drill Down:")
            # Filter out Unknown for drill down if desired, or keep it
            drill_options = city_backlog[city_backlog['city'] != 'Unknown']['city'].unique()
            sel_city_drill = st.selectbox("Select City for Zone Breakdown", options=drill_options)
            
            if sel_city_drill:
                zone_bk = backlog_df[backlog_df['city'] == sel_city_drill]['zone'].value_counts().reset_index()
                zone_bk.columns = ['zone', 'count']
                fig_zone_bk = px.bar(zone_bk, x='zone', y='count', title=f"Backlog in {sel_city_drill} by Zone")
                st.plotly_chart(fig_zone_bk, use_container_width=True)
        else:
            st.warning("No backlog data found for the current selection.")

        
    r3, r4 = st.columns(2)
    
    with r3:
        # Grouped Bar: SLA Compliance by Channel
        # Calculate compliance per channel
        if not resolved_tickets.empty:
            res_tickets_w_sla = resolved_tickets.copy()
            res_tickets_w_sla['sla_met'] = res_tickets_w_sla['resolution_hours'] <= res_tickets_w_sla['sla_target_hours']
            chan_sla = res_tickets_w_sla.groupby('ticket_channel')['sla_met'].mean().reset_index()
            chan_sla['sla_met'] = chan_sla['sla_met'] * 100
            
            fig_chan = px.bar(chan_sla, x='ticket_channel', y='sla_met', title="SLA Compliance % by Channel")
            st.plotly_chart(fig_chan, use_container_width=True)
        else:
            st.warning("No resolved tickets to show SLA data.")

    with r4:
        # Scatter: Outage Minutes vs Ticket Count by Zone
        # Agg tickets by zone
        zone_tkt_count = tickets_merged.groupby('zone').size().reset_index(name='ticket_count')
        # Agg outages by zone
        zone_outage = out_df.groupby('zone')['outage_duration_mins'].sum().reset_index()
        # Merge
        zone_corr = zone_tkt_count.merge(zone_outage, on='zone', how='outer').fillna(0)
        
        fig_scat = px.scatter(zone_corr, x='outage_duration_mins', y='ticket_count', hover_data=['zone'],
                              title="Correlation: Outage Mins vs Ticket Vol")
        st.plotly_chart(fig_scat, use_container_width=True)
        
    # --- FEATURE: SERVICE TIER CLASSIFICATION [cite: 190-199] ---
    st.subheader("Start-up Priority Tiers (Rule-Based)")
    tier_dist = tickets_merged['service_tier'].value_counts().reset_index()
    tier_dist.columns = ['Tier', 'Count']
    fig_tier = px.pie(tier_dist, names='Tier', values='Count', title="Ticket Distribution by Service Tier", hole=0.4)
    st.plotly_chart(fig_tier, use_container_width=True)

    # --- TABLE & DRILL DOWN [cite: 187-189] ---
    st.subheader("Zone Performance Drill-Down")
    
    # Create the summary table
    zone_stats = tickets_merged.groupby('zone').agg(
        Open_Tickets=('status', lambda x: x.isin(['Open', 'In Progress']).sum()),
        Avg_Res_Hours=('resolution_hours', 'mean')
    ).reset_index()
    
    # Merge with outage minutes
    zone_stats = zone_stats.merge(out_df.groupby('zone')['outage_duration_mins'].sum().reset_index(), on='zone', how='left').fillna(0)
    
    st.dataframe(zone_stats.sort_values(by='Open_Tickets', ascending=False), use_container_width=True)
    
    # Interaction
    selected_zone = st.selectbox("Select Zone to Inspect Details:", options=zone_stats['zone'].unique())
    
    if selected_zone:
        st.markdown(f"**Details for {selected_zone}**")
        zone_specific = tickets_merged[tickets_merged['zone'] == selected_zone]
        
        # Simple breakdown
        st.write("Ticket Categories in this Zone:")
        st.bar_chart(zone_specific['ticket_category'].value_counts())