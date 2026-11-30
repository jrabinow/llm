# require() in Aoraki: invariant checks in practice

Source: https://github.com/search?q=repo%3Ajobox-team%2FAoraki+require%28&type=code
Fetched: 2026-10-20
Cited by the Technical Standards page under: Fail fast and loud ("for practical real-life examples, see this search")
Form: the src/main hits of the linked code search, as returned by `gh search code`; the search itself shows the current set

---

src/main/kotlin/com/talus/aoraki/shared/providers/notification/dto/SendReceiptRequestDTO.kt
```kotlin
      "email" -> {
        require(!email.isNullOrBlank()) { "email is required when channel is 'email'" }
      }
...
      "sms" -> {
        require(!phone.isNullOrBlank()) { "phone is required when channel is 'sms'" }
      }
```

src/main/kotlin/com/talus/aoraki/shared/providers/notification/dto/SendInvoiceRequestDTO.kt
```kotlin
      "email" -> {
        require(!email.isNullOrBlank()) { "email is required when channel is 'email'" }
      }
...
      "sms" -> {
        require(!phone.isNullOrBlank()) { "phone is required when channel is 'sms'" }
      }
```

src/main/kotlin/com/talus/aoraki/payments/charges/service/TransactionRequestService.kt
```kotlin
  ): Charge {
    require(
        status == TransactionRequestStatus.PAID || status == TransactionRequestStatus.DECLINED,
...
    }
    require(createChargeDTO.paymentGatewayId.isNotBlank()) {
      "charge for request $transactionRequestId names no gateway transaction"
```

src/main/kotlin/com/talus/aoraki/shared/model/ShortId.kt
```kotlin
)
data class ShortId(val value: String) {
  init {
    require(value.matches(FORMAT)) { "Invalid short id" }
    val createdAt = Instant.ofEpochMilli(value.take(TIMESTAMP_LENGTH).toLong(BASE))
    require(createdAt in plausibleCreationWindow()) { "Invalid short id" }
    require(value.toSet().size > 1) { "Invalid short id" }
```

src/main/kotlin/com/talus/aoraki/payments/paymentlinks/dto/CreatePaymentLinkRequestDTO.kt
```kotlin
    // Validation: Either amount, allowCustomAmount, or lineItems must be set
    require(amount != null || allowCustomAmount || !lineItems.isNullOrEmpty()) {
      "Either amount must be specified, allow_custom_amount must be true, or line_items must be provided"
...
    expiresAt?.let {
      require(it.after(Timestamp(System.currentTimeMillis()))) {
        "expires_at must be in the future"
```

src/main/kotlin/com/talus/aoraki/settlements/payouts/service/PayoutService.kt
```kotlin
  ): TransactionListDTO {
    require(transactionList.transactions.size == transactionList.transactionCount) {
      throw BadDataException("transaction count doesn't match with value provided by API")
...
    val calculatedTransactionSum = transactionList.transactions.sumOf { it.amount }
    require(transactionList.transactionSum == calculatedTransactionSum) {
      throw BadDataException("transaction sum doesn't match with value provided by API")
```

src/main/kotlin/com/talus/aoraki/payments/charges/repository/TransactionRequestJdbcRepository.kt
```kotlin
    require(updated != 0) { "no transaction request ${transactionRequest.transactionRequestId}" }
  }
...
    require(updated != 0) { "no transaction request ${transactionRequest.transactionRequestId}" }
  }
```

src/main/kotlin/com/talus/aoraki/payments/providers/dalapi/api/DalapiApi.kt
```kotlin
    val typeToken: TypeToken<WrapperDTO<List<DalApiPayoutDTO>>> =
        object : TypeToken<WrapperDTO<List<DalApiPayoutDTO>>>() {}
    val serializedRet = gson.fromJson(ret.body, typeToken)
    require(serializedRet?.data != null) {
      throw BadDataException("dalApi null response for queryparams $queryParams")
    }
    return serializedRet.data
```

src/main/kotlin/com/talus/aoraki/payments/api/service/PaymentApiService.kt
```kotlin
    require(transactionRequest.paymentGatewayId.equals(fluidpayCharge.orderId)) {
      logger.error(
...
      require(transactionRequest.paymentGatewayId.equals(fluidpayInvoice.invoiceNumber)) {
        logger.error(
```

src/main/kotlin/com/talus/aoraki/payments/processedtransactions/service/ProcessedTransactionService.kt
```kotlin
      charge: Charge,
      refundAmount: Long,
  ): ProcessedTransaction {
    require(refundAmount > 0) { "refundAmount must be positive, got $refundAmount" }
    val processedTransactionId = TypeId.generate<ProcessedTransaction>()
    val processedTransaction =
        ProcessedTransaction(
```
