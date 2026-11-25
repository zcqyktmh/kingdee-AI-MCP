package hbfy.rpt;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** 仅处理已明确分配到单一订单分录的出库行；关联不明时拒绝猜测。 */
public final class SalesOrderLineMerge {
    public static final class Line {
        public final String orderId, entryId, billNo, materialMasterId;
        public final int sequence;
        public final BigDecimal ordered, orderAmount;
        private BigDecimal shipped = BigDecimal.ZERO;
        private BigDecimal shipmentAmount = BigDecimal.ZERO;
        private Line(String orderId, String entryId, String billNo, int sequence,
                     String materialMasterId, BigDecimal ordered, BigDecimal orderAmount) {
            this.orderId = orderId; this.entryId = entryId; this.billNo = billNo;
            this.sequence = sequence; this.materialMasterId = materialMasterId; this.ordered = ordered;
            this.orderAmount = orderAmount;
        }
        public BigDecimal shipped() { return shipped; }
        public BigDecimal shipmentAmount() { return shipmentAmount; }
        public BigDecimal remaining() { return ordered.subtract(shipped); }
    }
    private final Map<String, Line> orders = new LinkedHashMap<>();
    private final Set<String> shipments = new HashSet<>();
    private static String required(String value) {
        if (value == null || value.trim().isEmpty()) throw new IllegalArgumentException("标识不能为空");
        return value;
    }
    private static String key(String orderId, String entryId) {
        return required(orderId) + ":" + required(entryId);
    }
    public void addOrder(String orderId, String entryId, String billNo, int sequence,
                         String materialMasterId, BigDecimal quantity) {
        addOrder(orderId, entryId, billNo, sequence, materialMasterId, quantity, BigDecimal.ZERO);
    }
    public void addOrder(String orderId, String entryId, String billNo, int sequence,
                         String materialMasterId, BigDecimal quantity, BigDecimal amount) {
        if (quantity == null || amount == null || sequence < 1) throw new IllegalArgumentException("订单数量、金额或行号无效");
        String key = key(orderId, entryId);
        if (orders.containsKey(key)) throw new IllegalArgumentException("重复订单行");
        orders.put(key, new Line(orderId, entryId, required(billNo), sequence,
                                required(materialMasterId), quantity, amount));
    }
    public void addShipment(String shipmentEntryId, String orderId, String entryId,
                            String materialMasterId, BigDecimal quantity) {
        addShipment(shipmentEntryId, orderId, entryId, materialMasterId, quantity, BigDecimal.ZERO);
    }
    public void addShipment(String shipmentEntryId, String orderId, String entryId,
                            String materialMasterId, BigDecimal quantity, BigDecimal amount) {
        required(shipmentEntryId);
        if (quantity == null || amount == null) throw new IllegalArgumentException("出库数量或金额为空");
        Line line = orders.get(key(orderId, entryId));
        if (line == null || !line.materialMasterId.equals(required(materialMasterId)))
            throw new IllegalArgumentException("来源订单行不存在或物料不一致");
        if (!shipments.add(shipmentEntryId)) throw new IllegalArgumentException("重复出库行");
        line.shipped = line.shipped.add(quantity);
        line.shipmentAmount = line.shipmentAmount.add(amount);
    }
    public List<Line> lines() { return new ArrayList<>(orders.values()); }
}
