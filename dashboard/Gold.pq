// Create a text parameter called GoldFolder, for example C:\SupplyChainIQ\data\processed\gold.
// Paste this entire definition into a blank query named Gold. A table query is = Gold("dim_date").
(tableName as text) as table =>
let
    allowed = {
        "run_info", "dim_date", "dim_category", "dim_product", "dim_customer", "dim_seller",
        "dim_supplier", "fact_orders", "fact_order_items", "fact_daily_demand",
        "fact_monthly_demand", "fact_purchase_demand", "fact_forecast", "forecast_metrics",
        "fact_inventory_snapshot", "fact_replenishment", "fact_supplier_delivery"
    },
    filename = if List.Contains(allowed, tableName)
        then Text.TrimEnd(GoldFolder, {"\", "/"}) & "\" & tableName & ".csv"
        else error "Use a listed Gold table name without its extension.",
    source = Csv.Document(File.Contents(filename),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    headers = Table.PromoteHeaders(source, [PromoteAllScalars=true]),
    columns = Table.ColumnNames(headers),
    clean = Table.ReplaceValue(headers, "", null, Replacer.ReplaceValue, columns),
    dateFields = {"as_of","calendar_date","month_start","purchase_date","delivered_date",
        "estimated_date","demand_date","forecast_date","snapshot_date","ordered_date",
        "received_date","expected_date"},
    integers = {"year","month","day_of_week","lead_time_days","order_item_id","units",
        "actual_units","observations","on_hand","on_order","backorders","inventory_position",
        "observed_days","reorder_quantity","horizon"},
    decimals = {"weight_g","delivery_days","predicted_units","mae","rmse","wape","avg_daily_demand",
        "demand_std","forecast_units","safety_stock","reorder_point","days_remaining","service_z"},
    currency = {"price","freight_value","revenue"},
    booleans = {"is_late","is_selected","is_simulated"},
    logicalValue = (x as any) as nullable logical =>
        if x = null then null
        else if List.Contains({"true","t","1"}, Text.Lower(Text.From(x))) then true
        else if List.Contains({"false","f","0"}, Text.Lower(Text.From(x))) then false
        else error "Unrecognised Boolean value",
    flags = Table.TransformColumns(clean,
        List.Transform(List.Intersect({columns,booleans}), each {_,logicalValue,type nullable logical})),
    fieldType = (name as text) =>
        if List.Contains(dateFields,name) then type date
        else if List.Contains(integers,name) then Int64.Type
        else if List.Contains(decimals,name) then type number
        else if List.Contains(currency,name) then Currency.Type
        else type text,
    result = Table.TransformColumnTypes(flags,
        List.Transform(List.Difference(columns,booleans), each {_,fieldType(_)}), "en-US")
in
    result
