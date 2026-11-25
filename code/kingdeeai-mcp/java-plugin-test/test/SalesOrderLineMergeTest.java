package hbfy.rpt;

import java.math.BigDecimal;
import java.util.List;

public class SalesOrderLineMergeTest {
    public static void main(String[] args) {
        SalesOrderLineMerge merge = new SalesOrderLineMerge();
        merge.addOrder("1", "11", "SO-1", 1, "M1", new BigDecimal("10"), new BigDecimal("1130"));
        merge.addOrder("2", "21", "SO-2", 1, "M1", new BigDecimal("8"));
        merge.addShipment("S1", "1", "11", "M1", new BigDecimal("10"), new BigDecimal("1130"));
        merge.addShipment("S2", "2", "21", "M1", new BigDecimal("3"));
        List<SalesOrderLineMerge.Line> result = merge.lines();
        if (result.size() != 2 || result.get(0).remaining().compareTo(BigDecimal.ZERO) != 0
                || result.get(1).remaining().compareTo(new BigDecimal("5")) != 0
                || result.get(0).orderAmount.compareTo(new BigDecimal("1130")) != 0
                || result.get(0).shipmentAmount().compareTo(new BigDecimal("1130")) != 0) {
            throw new AssertionError("订单分录聚合错误");
        }
        try {
            merge.addShipment("S1", "1", "11", "M1", BigDecimal.ONE);
            throw new AssertionError("重复出库行必须拒绝");
        } catch (IllegalArgumentException expected) { }
        try {
            merge.addShipment("S3", "1", "11", "M2", BigDecimal.ONE);
            throw new AssertionError("物料不一致必须拒绝");
        } catch (IllegalArgumentException expected) { }
        SalesOrderLineMerge split = new SalesOrderLineMerge();
        split.addOrder("2616703118720642048", "2616703123921579008", "XSDD-261120-000001", 1,
                       "2616692452127420416", new BigDecimal("10"), new BigDecimal("1130"));
        split.addShipment("2616737721409875968", "2616703118720642048", "2616703123921579008",
                          "2616692452127420416", new BigDecimal("4"), new BigDecimal("452"));
        split.addShipment("other", "2616703118720642048", "2616703123921579008",
                          "2616692452127420416", new BigDecimal("6"), new BigDecimal("678"));
        SalesOrderLineMerge.Line line = split.lines().get(0);
        if (!line.billNo.equals("XSDD-261120-000001") || line.sequence != 1
                || line.shipped().compareTo(new BigDecimal("10")) != 0
                || line.shipmentAmount().compareTo(new BigDecimal("1130")) != 0
                || line.remaining().compareTo(BigDecimal.ZERO) != 0) {
            throw new AssertionError("多次出库累计或大整数标识处理错误");
        }
        System.out.println("SalesOrderLineMergeTest OK");
    }
}
