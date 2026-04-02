import streamlit as st
import pandas as pd
import weightipy as wp
import json
from io import BytesIO

st.set_page_config(page_title="Zone-Wise Weighing Automation", layout="wide")

st.title("🎯 Zone-Wise Survey Weighting Automation")
st.markdown("Apply multiple weighting steps zone-by-zone with custom targets")

# Initialize session state
if 'df' not in st.session_state:
    st.session_state.df = None
if 'weighted_df' not in st.session_state:
    st.session_state.weighted_df = None
if 'weighting_steps' not in st.session_state:
    st.session_state.weighting_steps = []
if 'zone_column' not in st.session_state:
    st.session_state.zone_column = None

# ==================== STEP 1: UPLOAD DATA ====================
st.header("📂 Step 1: Upload Your Data")
uploaded_file = st.file_uploader("Choose a CSV or Excel file", type=['csv', 'xlsx', 'xls'])

if uploaded_file is not None:
    try:
        # Check file type and read accordingly
        if uploaded_file.name.endswith('.csv'):
            st.session_state.df = pd.read_csv(uploaded_file)
        elif uploaded_file.name.endswith(('.xlsx', '.xls')):
            st.session_state.df = pd.read_excel(uploaded_file)
        
        st.success(f"✅ Data loaded successfully! Shape: {st.session_state.df.shape}")
        
        with st.expander("📊 Preview Data", expanded=False):
            st.dataframe(st.session_state.df.head(20))
            
        with st.expander("📋 Column Information"):
            col_info = pd.DataFrame({
                'Column': st.session_state.df.columns,
                'Type': st.session_state.df.dtypes.astype(str),
                'Non-Null Count': st.session_state.df.count(),
                'Unique Values': [st.session_state.df[col].nunique() for col in st.session_state.df.columns]
            })
            st.dataframe(col_info, use_container_width=True)
    except Exception as e:
        st.error(f"❌ Error loading file: {str(e)}")

# ==================== STEP 2: CONFIGURE ZONES ====================
if st.session_state.df is not None:
    st.header("🗺️ Step 2: Configure Zone Column (Optional)")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("**Do you want to apply different weights for different zones/regions?**")
        use_zones = st.radio(
            "Weighting Strategy",
            ["Single Weight for All Data", "Zone-Wise Weighting"],
            help="Zone-wise weighting allows different targets for different regions (North, South, Central, etc.)"
        )
    
    with col2:
        if use_zones == "Zone-Wise Weighting":
            st.session_state.zone_column = st.selectbox(
                "Select Zone Column",
                st.session_state.df.columns.tolist(),
                help="Column that contains zone/region information"
            )
            
            if st.session_state.zone_column:
                zones = st.session_state.df[st.session_state.zone_column].unique()
                st.info(f"**Zones found:** {', '.join(map(str, zones))}")
        else:
            st.session_state.zone_column = None

# ==================== STEP 3: CONFIGURE WEIGHTING STEPS ====================
if st.session_state.df is not None:
    st.header("⚙️ Step 3: Configure Weighting Steps")
    
    st.markdown("""
    **Add multiple weight columns** - each creates an independent weighted column.
    - Each weight column can use different variable combinations
    - All weight columns are applied independently (not sequentially)
    - Create as many weight columns as needed
    """)
    
    # Add new weighting step
    with st.expander("➕ Add New Weight Column", expanded=True):
        step_name = st.text_input(
            "Weight Column Name",
            value=f"Weight_{len(st.session_state.weighting_steps) + 1}",
            help="Name for this weight column (e.g., 'AE21_only', 'Gender+AE21', 'Full_Weight')"
        )
        
        available_columns = st.session_state.df.columns.tolist()
        selected_vars = st.multiselect(
            "Select Variables to Weight",
            available_columns,
            help="Choose columns to include in this weighting step"
        )
        
        if selected_vars:
            st.markdown("### 📊 Define Targets")
            
            # Check if we need zone-specific targets
            if st.session_state.zone_column:
                zones = st.session_state.df[st.session_state.zone_column].unique().tolist()
                st.info(f"💡 **Zone-wise weighting enabled!** Configure targets for all zones: {', '.join(map(str, zones))}")
            
            # Initialize step_targets structure
            if st.session_state.zone_column:
                # Zone-wise: {zone1: {var1: {...}, var2: {...}}, zone2: {...}}
                step_targets = {zone: {} for zone in zones}
            else:
                # Single: {var1: {...}, var2: {...}}
                step_targets = {}
            
            # For each selected variable, get targets
            for var in selected_vars:
                st.markdown(f"#### {var}")
                
                unique_vals = st.session_state.df[var].dropna().unique()
                
                if st.session_state.zone_column:
                    # Zone-wise: Show tabs for each zone
                    zone_tabs = st.tabs([f"📍 {zone}" for zone in zones])
                    
                    for zone_idx, zone in enumerate(zones):
                        with zone_tabs[zone_idx]:
                            # Get current distribution for this zone
                            zone_data = st.session_state.df[st.session_state.df[st.session_state.zone_column] == zone]
                            current_dist = zone_data[var].value_counts(normalize=True) if len(zone_data) > 0 else pd.Series()
                            
                            col1, col2 = st.columns(2)
                            
                            with col1:
                                st.markdown("**Current Distribution:**")
                                if len(current_dist) > 0:
                                    dist_df = pd.DataFrame({
                                        'Category': current_dist.index,
                                        'Proportion': (current_dist.values * 100).round(2)
                                    })
                                    st.dataframe(dist_df, use_container_width=True)
                                else:
                                    st.warning("No data in this zone")
                            
                            with col2:
                                st.markdown("**Target Proportions (%):**")
                                
                                input_method = st.radio(
                                    "Input method",
                                    ["Manual", "JSON"],
                                    key=f"method_{var}_{zone}_{len(st.session_state.weighting_steps)}",
                                    horizontal=True
                                )
                                
                                var_targets = {}
                                
                                if input_method == "Manual":
                                    for val in unique_vals:
                                        default = float(current_dist.get(val, 0) * 100) if len(current_dist) > 0 else 0.0
                                        pct = st.number_input(
                                            f"{val}",
                                            min_value=0.0,
                                            max_value=100.0,
                                            value=default,
                                            step=0.1,
                                            key=f"target_{var}_{val}_{zone}_{len(st.session_state.weighting_steps)}"
                                        )
                                        var_targets[str(val)] = pct / 100
                                else:
                                    default_json = {str(k): float(v * 100) for k, v in current_dist.items()} if len(current_dist) > 0 else {}
                                    json_input = st.text_area(
                                        "JSON (percentages)",
                                        value=json.dumps(default_json, indent=2),
                                        height=150,
                                        key=f"json_{var}_{zone}_{len(st.session_state.weighting_steps)}"
                                    )
                                    try:
                                        parsed = json.loads(json_input)
                                        var_targets = {k: v / 100 for k, v in parsed.items()}
                                    except:
                                        st.error("Invalid JSON")
                                
                                # Validate sum
                                if var_targets:
                                    total = sum(var_targets.values())
                                    if abs(total - 1.0) > 0.01:
                                        st.warning(f"⚠️ Sum = {total:.4f} (should be 1.0)")
                                    else:
                                        st.success(f"✅ Sum = {total:.4f}")
                            
                            step_targets[zone][var] = var_targets
                
                else:
                    # Non-zone-wise: Single set of targets
                    current_dist = st.session_state.df[var].value_counts(normalize=True)
                    
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.markdown("**Current Distribution:**")
                        dist_df = pd.DataFrame({
                            'Category': current_dist.index,
                            'Proportion': (current_dist.values * 100).round(2)
                        })
                        st.dataframe(dist_df, use_container_width=True)
                    
                    with col2:
                        st.markdown("**Target Proportions (%):**")
                        
                        input_method = st.radio(
                            "Input method",
                            ["Manual", "JSON"],
                            key=f"method_{var}_{len(st.session_state.weighting_steps)}",
                            horizontal=True
                        )
                        
                        var_targets = {}
                        
                        if input_method == "Manual":
                            for val in unique_vals:
                                default = float(current_dist.get(val, 0) * 100)
                                pct = st.number_input(
                                    f"{val}",
                                    min_value=0.0,
                                    max_value=100.0,
                                    value=default,
                                    step=0.1,
                                    key=f"target_{var}_{val}_{len(st.session_state.weighting_steps)}"
                                )
                                var_targets[str(val)] = pct / 100
                        else:
                            default_json = {str(k): float(v * 100) for k, v in current_dist.items()}
                            json_input = st.text_area(
                                "JSON (percentages)",
                                value=json.dumps(default_json, indent=2),
                                height=150,
                                key=f"json_{var}_{len(st.session_state.weighting_steps)}"
                            )
                            try:
                                parsed = json.loads(json_input)
                                var_targets = {k: v / 100 for k, v in parsed.items()}
                            except:
                                st.error("Invalid JSON")
                        
                        # Validate sum
                        if var_targets:
                            total = sum(var_targets.values())
                            if abs(total - 1.0) > 0.01:
                                st.warning(f"⚠️ Sum = {total:.4f} (should be 1.0)")
                            else:
                                st.success(f"✅ Sum = {total:.4f}")
                    
                    step_targets[var] = var_targets
            
            # Add step button
            if st.button("✅ Add This Weight Column", type="primary"):
                if not step_targets:
                    st.error("Please configure targets for at least one variable")
                elif not step_name.strip():
                    st.error("Please provide a weight column name")
                elif any(step['name'] == step_name for step in st.session_state.weighting_steps):
                    st.error(f"Weight column '{step_name}' already exists. Please use a different name.")
                else:
                    # Validate all targets sum to 1.0
                    all_valid = True
                    
                    if st.session_state.zone_column:
                        # Validate zone-wise targets
                        for zone, zone_targets in step_targets.items():
                            for var, targets in zone_targets.items():
                                if targets:
                                    total = sum(targets.values())
                                    if abs(total - 1.0) > 0.01:
                                        st.error(f"Zone '{zone}', Variable '{var}': proportions sum to {total:.4f}, must sum to 1.0")
                                        all_valid = False
                    else:
                        # Validate single targets
                        for var, targets in step_targets.items():
                            if targets:
                                total = sum(targets.values())
                                if abs(total - 1.0) > 0.01:
                                    st.error(f"Variable '{var}': proportions sum to {total:.4f}, must sum to 1.0")
                                    all_valid = False
                    
                    if all_valid:
                        new_step = {
                            'name': step_name,
                            'variables': selected_vars,
                            'targets': step_targets,
                            'zone_specific': st.session_state.zone_column is not None
                        }
                        st.session_state.weighting_steps.append(new_step)
                        st.success(f"✅ Added weight column: {step_name}")
                        st.rerun()
    
    # Display configured steps
    if st.session_state.weighting_steps:
        st.markdown("---")
        st.subheader("📋 Configured Weight Columns")
        
        st.info(f"✅ **{len(st.session_state.weighting_steps)} weight columns** will be created independently")
        
        for idx, step in enumerate(st.session_state.weighting_steps):
            with st.expander(f"**{idx + 1}. {step['name']}**", expanded=False):
                st.markdown(f"**Variables:** {', '.join(step['variables'])}")
                st.markdown("**Targets:**")
                
                if step.get('zone_specific', False) and isinstance(step['targets'], dict):
                    # Zone-wise targets
                    for zone, zone_targets in step['targets'].items():
                        st.markdown(f"**Zone: {zone}**")
                        for var, targets in zone_targets.items():
                            st.write(f"*{var}:*")
                            targets_df = pd.DataFrame([
                                {'Category': k, 'Target %': f"{v*100:.2f}%"}
                                for k, v in targets.items()
                            ])
                            st.dataframe(targets_df, use_container_width=True)
                else:
                    # Single targets
                    for var, targets in step['targets'].items():
                        st.write(f"*{var}:*")
                        targets_df = pd.DataFrame([
                            {'Category': k, 'Target %': f"{v*100:.2f}%"}
                            for k, v in targets.items()
                        ])
                        st.dataframe(targets_df, use_container_width=True)
                
                if st.button(f"🗑️ Remove", key=f"remove_{idx}"):
                    st.session_state.weighting_steps.pop(idx)
                    st.rerun()

# ==================== STEP 4: APPLY WEIGHTING ====================
if st.session_state.df is not None and st.session_state.weighting_steps:
    st.header("🚀 Step 4: Apply Weighting")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Data Rows", st.session_state.df.shape[0])
    with col2:
        st.metric("Weight Columns", len(st.session_state.weighting_steps))
    with col3:
        if st.session_state.zone_column:
            zones_count = st.session_state.df[st.session_state.zone_column].nunique()
            st.metric("Zones", zones_count)
        else:
            st.metric("Zones", "N/A")
    
    st.info(f"💡 This will create **{len(st.session_state.weighting_steps)} independent weight columns**: {', '.join([s['name'] for s in st.session_state.weighting_steps])}")
    
    if st.button("🎯 Generate All Weight Columns", type="primary", use_container_width=True):
        try:
            with st.spinner("Generating weight columns..."):
                
                if st.session_state.zone_column:
                    # Zone-wise weighting
                    zones = st.session_state.df[st.session_state.zone_column].unique()
                    weighted_dfs = []
                    
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    total_operations = len(zones) * len(st.session_state.weighting_steps)
                    current_operation = 0
                    
                    for zone_idx, zone in enumerate(zones):
                        status_text.text(f"Processing zone: {zone}")
                        
                        # Filter data for this zone - get ORIGINAL data including ALL columns
                        original_zone_data = st.session_state.df[
                            st.session_state.df[st.session_state.zone_column] == zone
                        ].copy()
                        
                        # Apply each weight column INDEPENDENTLY from original data
                        for step_idx, step in enumerate(st.session_state.weighting_steps):
                            status_text.text(f"Zone: {zone} | Creating: {step['name']}")
                            
                            # Get zone-specific targets
                            if step.get('zone_specific', False) and zone in step['targets']:
                                zone_targets = step['targets'][zone]
                            else:
                                zone_targets = step['targets']
                            
                            # Start from original zone data each time
                            df_temp = original_zone_data[list(set(original_zone_data.columns) | set(step['variables']))].copy()
                            
                            scheme = wp.scheme_from_dict(zone_targets)
                            df_temp = wp.weight_dataframe(
                                df=df_temp,
                                scheme=scheme,
                                weight_column=step['name']
                            )
                            
                            # Copy the weight column back to original_zone_data
                            original_zone_data[step['name']] = df_temp[step['name']]
                            
                            current_operation += 1
                            progress_bar.progress(current_operation / total_operations)
                        
                        weighted_dfs.append(original_zone_data)
                    
                    # Combine all zones
                    st.session_state.weighted_df = pd.concat(weighted_dfs, ignore_index=True)
                    status_text.text("✅ All weight columns created!")
                    
                else:
                    # Single weighting (no zones)
                    original_data = st.session_state.df.copy()
                    
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # Apply each weight column INDEPENDENTLY
                    for step_idx, step in enumerate(st.session_state.weighting_steps):
                        status_text.text(f"Creating weight column: {step['name']}")
                        
                        # Start from original data each time - include all columns
                        df_temp = original_data[list(set(original_data.columns) | set(step['variables']))].copy()
                        
                        scheme = wp.scheme_from_dict(step['targets'])
                        df_temp = wp.weight_dataframe(
                            df=df_temp,
                            scheme=scheme,
                            weight_column=step['name']
                        )
                        
                        # Copy the weight column back to original_data
                        original_data[step['name']] = df_temp[step['name']]
                        
                        progress_bar.progress((step_idx + 1) / len(st.session_state.weighting_steps))
                    
                    st.session_state.weighted_df = original_data
                    status_text.text("✅ All weight columns created!")
                
                st.success(f"✅ Successfully created {len(st.session_state.weighting_steps)} independent weight columns!")
                st.balloons()
        
        except Exception as e:
            st.error(f"❌ Error during weighting: {str(e)}")
            st.exception(e)

# ==================== STEP 5: RESULTS ====================
if st.session_state.weighted_df is not None:
    st.header("📊 Step 5: Results & Export")
    
    tabs = st.tabs(["Weighted Data", "Weight Statistics", "Validation", "Export"])
    
    with tabs[0]:
        st.subheader("Weighted Dataset")
        st.dataframe(st.session_state.weighted_df.head(50))
        
        # Show weight columns
        weight_cols = [col for col in st.session_state.weighted_df.columns 
                      if col.lower().startswith('weight') or 
                      any(step['name'] == col for step in st.session_state.weighting_steps)]
        
        if weight_cols:
            st.markdown(f"**Weight columns created:** {', '.join(weight_cols)}")
    
    with tabs[1]:
        st.subheader("Weight Column Statistics")
        
        weight_cols = [step['name'] for step in st.session_state.weighting_steps]
        
        for weight_col in weight_cols:
            if weight_col in st.session_state.weighted_df.columns:
                st.markdown(f"### {weight_col}")
                
                stats = st.session_state.weighted_df[weight_col].describe()
                
                col1, col2, col3, col4, col5 = st.columns(5)
                col1.metric("Mean", f"{stats['mean']:.4f}")
                col2.metric("Median", f"{stats['50%']:.4f}")
                col3.metric("Std Dev", f"{stats['std']:.4f}")
                col4.metric("Min", f"{stats['min']:.4f}")
                col5.metric("Max", f"{stats['max']:.4f}")
                
                st.dataframe(stats, use_container_width=True)
    
    with tabs[2]:
        st.subheader("Validation: Weighted vs Target")
        
        # Select which weight column to validate
        weight_cols = [step['name'] for step in st.session_state.weighting_steps]
        
        if len(weight_cols) > 1:
            selected_weight = st.selectbox(
                "Select Weight Column to Validate",
                weight_cols,
                help="Choose which weight column to validate against targets"
            )
        else:
            selected_weight = weight_cols[0] if weight_cols else None
        
        if selected_weight:
            # Find the corresponding step
            step = next((s for s in st.session_state.weighting_steps if s['name'] == selected_weight), None)
            
            if step:
                st.markdown(f"### Validating: {step['name']}")
                
                weight_col = step['name']
                
                if weight_col in st.session_state.weighted_df.columns:
                    for var in step['variables']:
                        st.markdown(f"#### {var}")
                        
                        # Calculate weighted distribution
                        weighted_sum = st.session_state.weighted_df.groupby(var)[weight_col].sum()
                        weighted_dist = weighted_sum / weighted_sum.sum()
                        
                        # Compare with targets
                        target_dict = step['targets'].get(var, {})
                        
                        comparison = pd.DataFrame({
                            'Category': list(target_dict.keys()),
                            'Target %': [v * 100 for v in target_dict.values()],
                            'Weighted %': [weighted_dist.get(cat, 0) * 100 for cat in target_dict.keys()],
                        })
                        comparison['Difference'] = abs(comparison['Weighted %'] - comparison['Target %'])
                        comparison['Status'] = comparison['Difference'].apply(lambda x: '✅' if x < 2 else '⚠️')
                        
                        st.dataframe(comparison.round(2), use_container_width=True)
                        
                        max_diff = comparison['Difference'].max()
                        if max_diff < 2:
                            st.success(f"✅ All categories within 2% tolerance (max diff: {max_diff:.2f}%)")
                        else:
                            st.warning(f"⚠️ Some categories exceed 2% tolerance (max diff: {max_diff:.2f}%)")
    
    with tabs[3]:
        st.subheader("📥 Export Weighted Data")
        
        # CSV Export
        csv = st.session_state.weighted_df.to_csv(index=False)
        st.download_button(
            label="⬇️ Download as CSV",
            data=csv,
            file_name="weighted_data.csv",
            mime="text/csv",
            use_container_width=True
        )
        
        # Excel Export
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            st.session_state.weighted_df.to_excel(writer, index=False, sheet_name='Weighted Data')
        
        excel_data = output.getvalue()
        st.download_button(
            label="⬇️ Download as Excel",
            data=excel_data,
            file_name="weighted_data.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )
        
        st.info(f"💾 Total rows: {st.session_state.weighted_df.shape[0]} | Total columns: {st.session_state.weighted_df.shape[1]}")

# ==================== SIDEBAR ====================
with st.sidebar:
    st.header("📖 How to Use")
    st.markdown("""
    ### Steps:
    1. **Upload CSV** with your survey data
    2. **Select Zone Column** (optional) for zone-wise weighting
    3. **Add Weight Columns** - create as many as you need:
       - Each weight column is independent
       - Select different variable combinations
       - Different targets for each column
    4. **Apply Weighting** - generates all columns
    5. **Download Results** - export to CSV/Excel
    
    ---
    
    ### 💡 Zone-Wise Weighting
    - Apply different targets for each zone/region
    - Each zone processed independently
    - Results combined automatically
    
    ### 🎯 Multiple Independent Weights
    Create different weight columns like:
    - **Weight_AE21**: Only `AE 2021` variable
    - **Weight_Gender_AE21**: `Gender` + `AE 2021`
    - **Weight_Caste_AE21**: `Caste` + `AE 2021`
    - **Weight_Full**: `Gender` + `Caste` + `Age Group` + `AE 2021`
    
    **Each column is calculated independently from original data!**
    
    ---
    
    **Powered by weightipy**
    """)
    
    if st.button("🔄 Reset All", type="secondary"):
        st.session_state.df = None
        st.session_state.weighted_df = None
        st.session_state.weighting_steps = []
        st.session_state.zone_column = None
        st.rerun()
