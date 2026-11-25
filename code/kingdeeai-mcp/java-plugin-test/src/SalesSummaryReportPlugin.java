package hbfy.rpt;

import java.math.BigDecimal;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import kd.bos.algo.Algo;
import kd.bos.algo.DataSet;
import kd.bos.algo.DataType;
import kd.bos.algo.Row;
import kd.bos.algo.RowMeta;
import kd.bos.algo.RowMetaFactory;
import kd.bos.dataentity.entity.DynamicObject;
import kd.bos.dataentity.entity.LocaleString;
import kd.bos.entity.report.AbstractReportListDataPlugin;
import kd.bos.entity.report.AbstractReportColumn;
import kd.bos.entity.report.FilterInfo;
import kd.bos.entity.report.ReportColumn;
import kd.bos.entity.report.ReportQueryParam;
import kd.bos.orm.query.QFilter;
import kd.bos.servicehelper.QueryServiceHelper;

/**
 * 销售汇总报表数据插件。
 *
 * 按已审核销售订单及明细行汇总直接关联的已审核销售出库，日期以订单日期为准；
 * 数量、金额按订单行累计，未出库数量 = 下单数量 - 发货数量。
 * 过滤字段：hbfy_flt_customer、hbfy_flt_material、hbfy_order_date_from / to。
 */
public class SalesSummaryReportPlugin extends AbstractReportListDataPlugin {

    // 列名必须与报表实体字段 key 一致（hbfy_ 前缀为当前开发商前缀）
    private static final String[] COLUMNS = {
        "hbfy_order_no", "hbfy_order_line", "hbfy_customer_number", "hbfy_customer_name", "hbfy_material_number", "hbfy_material_name", "hbfy_period",
        "hbfy_order_qty", "hbfy_order_amount", "hbfy_outbound_qty", "hbfy_outbound_amount", "hbfy_unshipped_qty"
    };

    private static final DataType[] TYPES = {
        DataType.StringType, DataType.StringType, DataType.StringType, DataType.StringType, DataType.StringType, DataType.StringType, DataType.StringType,
        DataType.BigDecimalType, DataType.BigDecimalType, DataType.BigDecimalType, DataType.BigDecimalType, DataType.BigDecimalType
    };

    // 两侧统一使用物料主标识；出库通过关联子实体的来源单据及来源行 ID 连接。
    private static final String ORDER_FIELDS =
        "id as order_id,billno as order_no,bizdate as order_date,customer.number as customer_number,customer.name as customer_name,"
        + "billentry.id as entry_id,billentry.seq as entry_seq,billentry.materialmasterid as material_id,"
        + "billentry.qty as qty,billentry.amountandtax as amount";
    private static final String OUT_FIELDS =
        "billentry.id as shipment_entry,billentry.materialmasterid as material_id,"
        + "billentry.qty as qty,billentry.amountandtax as amount,"
        + "billentry.billentry_lk.billentry_lk_sbillid as order_id,"
        + "billentry.billentry_lk.billentry_lk_sid as entry_id";

    private static String id(Object value) {
        if (value instanceof DynamicObject) value = ((DynamicObject) value).getPkValue();
        return value == null ? "" : String.valueOf(value);
    }
    private static BigDecimal number(BigDecimal value) { return value == null ? BigDecimal.ZERO : value; }
    private static String selectedNumber(FilterInfo filter, String key) {
        if (filter == null) return "";
        Object value = filter.getValue(key);
        if (value == null) return "";
        if (value instanceof DynamicObject) {
            String number = ((DynamicObject) value).getString("number");
            if (number == null || number.isEmpty()) throw new IllegalStateException("基础资料缺少编码: " + key);
            return number;
        }
        throw new IllegalStateException("未识别的基础资料筛选值: " + key + " (" + value.getClass().getName() + ")");
    }
    @Override
    public DataSet query(ReportQueryParam param, Object selectedObj) throws Throwable {
        FilterInfo f = param == null ? null : param.getFilter();
        String customer = selectedNumber(f, "hbfy_flt_customer");
        String material = selectedNumber(f, "hbfy_flt_material");
        Date start = f == null ? null : f.getDate("hbfy_order_date_from");
        Date end = f == null ? null : f.getDate("hbfy_order_date_to");
        if (start != null && end != null && start.after(end)) throw new IllegalArgumentException("订单日期起不能晚于日期止");
        String algo = getClass().getName();
        List<QFilter> filters = new ArrayList<>();
        filters.add(new QFilter("billstatus", "=", "C"));
        if (!customer.isEmpty()) filters.add(new QFilter("customer.number", "=", customer));
        if (start != null) filters.add(new QFilter("bizdate", ">=", start));
        if (end != null) { java.util.Calendar c = java.util.Calendar.getInstance(); c.setTime(end); c.add(java.util.Calendar.DATE, 1); filters.add(new QFilter("bizdate", "<", c.getTime())); }
        SalesOrderLineMerge merge = new SalesOrderLineMerge();
        Map<String,Object[]> details = new LinkedHashMap<>();
        Set<Long> materialIds = new LinkedHashSet<>();
        Set<Long> orderIds = new LinkedHashSet<>();
        DataSet orders = QueryServiceHelper.queryDataSet(algo + ".orders", "sm_salorder", ORDER_FIELDS, filters.toArray(new QFilter[0]), null);
        try {
            while (orders.hasNext()) {
                Row row=orders.next(); String oid=id(row.get("order_id")); String eid=id(row.get("entry_id")); String mid=id(row.get("material_id"));
                if (oid.isEmpty() || eid.isEmpty() || mid.isEmpty()) throw new IllegalStateException("订单行缺少主键或物料主标识");
                int seq=Integer.parseInt(String.valueOf(row.get("entry_seq")));
                merge.addOrder(oid,eid,row.getString("order_no"),seq,mid,number(row.getBigDecimal("qty")),number(row.getBigDecimal("amount")));
                details.put(oid+":"+eid,new Object[]{row.getString("customer_number"),row.getString("customer_name"),row.getDate("order_date")});
                orderIds.add(Long.valueOf(oid)); materialIds.add(Long.valueOf(mid));
            }
        } finally { orders.close(); }
        if (!orderIds.isEmpty()) {
            QFilter[] outFilters={new QFilter("billstatus","=","C"),new QFilter("billentry.billentry_lk.billentry_lk_sbillid","in",orderIds.toArray(new Long[0]))};
            DataSet outs=QueryServiceHelper.queryDataSet(algo+".outs","im_saloutbill",OUT_FIELDS,outFilters,null);
            try {
                while (outs.hasNext()) {
                    Row row=outs.next(); String oid=id(row.get("order_id")); String eid=id(row.get("entry_id"));
                    if (!details.containsKey(oid+":"+eid)) continue;
                    merge.addShipment(id(row.get("shipment_entry")),oid,eid,id(row.get("material_id")),number(row.getBigDecimal("qty")),number(row.getBigDecimal("amount")));
                }
            } finally { outs.close(); }
        }
        Map<String,String[]> materials=new LinkedHashMap<>();
        if (!materialIds.isEmpty()) {
            DataSet ds=QueryServiceHelper.queryDataSet(algo+".materials","bd_material","masterid as m_id,number as m_number,name as m_name",new QFilter[]{new QFilter("masterid","in",materialIds.toArray(new Long[0]))},null);
            try { while(ds.hasNext()){ Row r=ds.next(); String mid=id(r.get("m_id")); String[] val={r.getString("m_number"),r.getString("m_name")}; String[] old=materials.putIfAbsent(mid,val); if(old!=null && !java.util.Objects.equals(old[0],val[0])) throw new IllegalStateException("同物料主标识对应多个编码: "+mid); } } finally {ds.close();}
        }
        List<Object[]> rows=new ArrayList<>(); SimpleDateFormat month=new SimpleDateFormat("yyyy-MM");
        for(SalesOrderLineMerge.Line line:merge.lines()) {
            Object[] detail=details.get(line.orderId+":"+line.entryId); String[] mat=materials.get(line.materialMasterId);
            if(mat==null) throw new IllegalStateException("无法解析物料主标识: "+line.materialMasterId);
            if(!material.isEmpty() && !material.equals(mat[0])) continue;
            Date date=(Date)detail[2];
            rows.add(new Object[]{line.billNo,String.valueOf(line.sequence),detail[0],detail[1],mat[0],mat[1],date==null?"":month.format(date),line.ordered,line.orderAmount,line.shipped(),line.shipmentAmount(),line.remaining()});
        }
        return Algo.create(algo).createDataSet(rows,RowMetaFactory.createRowMeta(COLUMNS,TYPES));
    }

    /**
     * 报表列在这里声明，页面不需要（也无法用通用元数据接口）单独建列控件。
     * 动态列展示订单行、客户、物料、数量及价税合计。
     */
    @Override
    public List<AbstractReportColumn> getColumns(List<AbstractReportColumn> columns) throws Throwable {
        List<AbstractReportColumn> result = columns == null ? new ArrayList<>() : columns;
        String[][] specs = {
            {"销售订单号", "hbfy_order_no", ReportColumn.TYPE_TEXT},
            {"订单行号", "hbfy_order_line", ReportColumn.TYPE_TEXT},
            {"客户编码", "hbfy_customer_number", ReportColumn.TYPE_TEXT},
            {"客户名称", "hbfy_customer_name", ReportColumn.TYPE_TEXT},
            {"物料编码", "hbfy_material_number", ReportColumn.TYPE_TEXT},
            {"物料名称", "hbfy_material_name", ReportColumn.TYPE_TEXT},
            {"期间", "hbfy_period", ReportColumn.TYPE_TEXT},
            {"下单数量", "hbfy_order_qty", ReportColumn.TYPE_QTY},
            {"下单金额", "hbfy_order_amount", ReportColumn.TYPE_AMOUNT},
            {"发货数量", "hbfy_outbound_qty", ReportColumn.TYPE_QTY},
            {"发货金额", "hbfy_outbound_amount", ReportColumn.TYPE_AMOUNT},
            {"未出库数量", "hbfy_unshipped_qty", ReportColumn.TYPE_QTY},
        };
        for (String[] spec : specs) {
            ReportColumn column = new ReportColumn();
            column.setCaption(new LocaleString(spec[0]));
            column.setFieldKey(spec[1]);
            column.setFieldType(spec[2]);
            column.setWidth(new LocaleString("120"));
            if (ReportColumn.TYPE_AMOUNT.equals(spec[2]) || ReportColumn.TYPE_QTY.equals(spec[2])) {
                column.setScale(2);
                column.setZeroShow(true);
            }
            result.add(column);
        }
        return result;
    }

}
