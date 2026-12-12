package id.bgap.pos

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import id.bgap.pos.scanner.ScannerActivity
import id.bgap.pos.ui.theme.BgapTheme
import org.json.JSONObject
import java.util.UUID

class MainActivity : ComponentActivity() {
    private val viewModel: AppViewModel by viewModels()
    private val scannerLauncher = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == RESULT_OK) result.data?.getStringExtra("barcode_value")?.takeIf { it.isNotBlank() }?.let(viewModel::onBarcodeScanned)
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            BgapTheme {
                val nav = rememberNavController()
                val state by viewModel.state.collectAsStateWithLifecycle()
                LaunchedEffect(state.isLoggedIn) {
                    val current = nav.currentBackStackEntry?.destination?.route
                    if (state.isLoggedIn && current == "login") nav.navigate("dashboard") { popUpTo("login") { inclusive = true } }
                    else if (!state.isLoggedIn && current != "login") nav.navigate("login") { popUpTo("dashboard") { inclusive = true } }
                }
                NavHost(navController = nav, startDestination = if (state.isLoggedIn) "dashboard" else "login") {
                    composable("login") { LoginScreen(state, onLogin = viewModel::login, onSettings = { nav.navigate("settings") }) }
                    composable("settings") { SettingsScreen(state.serverUrl, state.token, state.isBusy, state.serverMessage, { nav.popBackStack() }, viewModel::saveSettingsAndCheck, viewModel::checkHealth) }
                    composable("dashboard") { DashboardScreen(state, onNavigate = { nav.navigate(it) }, onScan = { scannerLauncher.launch(Intent(this@MainActivity, ScannerActivity::class.java)) }, onRefresh = { viewModel.checkHealth(); viewModel.loadDashboardData() }, onLogout = viewModel::logout, onSettings = { nav.navigate("settings") }) }
                    composable("items") { ItemsScreen(state, viewModel::loadItems, viewModel::createItem, onBack = { nav.popBackStack() }) }
                    composable("unit") { UnitScreen(state, viewModel::lookupUnit, onScan = { scannerLauncher.launch(Intent(this@MainActivity, ScannerActivity::class.java)) }, onBack = { nav.popBackStack() }) }
                    composable("sales") { SalesScreen(state, viewModel::loadItems, viewModel::loadCash, viewModel::submitSale, onScan = { scannerLauncher.launch(Intent(this@MainActivity, ScannerActivity::class.java)) }, onBack = { nav.popBackStack() }) }
                    composable("customers") { CustomersScreen(state, viewModel::loadCustomers, viewModel::createCustomer, onBack = { nav.popBackStack() }) }
                    composable("cash") { CashScreen(state, viewModel::loadCash, viewModel::createCashMutation, onBack = { nav.popBackStack() }) }
                    composable("purchases") { PurchaseScreen(state, viewModel::loadItems, { viewModel.loadSuppliers("") }, viewModel::loadCash, viewModel::submitPurchase, onBack = { nav.popBackStack() }) }
                    composable("expenses") { ExpenseScreen(state, viewModel::loadCash, viewModel::submitExpense, onBack = { nav.popBackStack() }) }
                    composable("sync") { SyncScreen(state, viewModel::refreshQueue, viewModel::syncEvents, onBack = { nav.popBackStack() }) }
                    composable("module/{title}", arguments = listOf(navArgument("title") { type = NavType.StringType })) { entry -> ModuleScreen(android.net.Uri.decode(entry.arguments?.getString("title").orEmpty()), { nav.popBackStack() }) }
                }
            }
        }
    }
}

@Composable private fun LoginScreen(state: AppUiState, onLogin: (String, String) -> Unit, onSettings: () -> Unit) {
    var username by remember { mutableStateOf("admin") }; var password by remember { mutableStateOf("") }
    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
        Text("BGAP POS", style = MaterialTheme.typography.headlineLarge)
        Text("Masuk ke sistem operasional toko")
        Spacer(Modifier.height(24.dp))
        OutlinedTextField(username, { username = it }, label = { Text("Username") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(password, { password = it }, label = { Text("Password") }, visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(12.dp))
        Button(onClick = { onLogin(username, password) }, enabled = !state.isBusy && password.isNotBlank(), modifier = Modifier.fillMaxWidth()) { Text(if (state.isBusy) "Memproses…" else "Login") }
        TextButton(onClick = onSettings) { Text("Pengaturan server") }
        Text(state.message, color = MaterialTheme.colorScheme.error)
        Text("Gunakan akun kasir yang dibuat pada BGAP POS Desktop.", style = MaterialTheme.typography.bodySmall)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun DashboardScreen(state: AppUiState, onNavigate: (String) -> Unit, onScan: () -> Unit, onRefresh: () -> Unit, onLogout: () -> Unit, onSettings: () -> Unit) {
    Scaffold(topBar = { TopAppBar(title = { Text("BGAP POS") }, actions = { IconButton(onClick = onSettings) { Icon(Icons.Default.Settings, "Pengaturan") }; TextButton(onClick = onLogout) { Text("Keluar") } }) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Dashboard", style = MaterialTheme.typography.headlineSmall)
            Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(16.dp)) { Text("Server: ${if (state.connection == ConnectionState.CONNECTED) "ONLINE" else if (state.connection == ConnectionState.DISCONNECTED) "OFFLINE" else "BELUM DIUJI"}"); Text(state.serverMessage); TextButton(onClick = onRefresh) { Text("Refresh") } } }
            Text("Pengguna: ${state.username}")
            val today = state.dashboard["today"] as? Map<*, *>
            val inventory = state.dashboard["items"] as? Map<*, *>
            Card(Modifier.fillMaxWidth()) { Column(Modifier.padding(14.dp)) {
                Text("Ringkasan hari ini", style = MaterialTheme.typography.titleMedium)
                Text("Transaksi: ${today?.get("sales_count") ?: 0}")
                Text("Omzet: ${today?.get("sales_total") ?: 0}")
                Text("Jenis barang: ${inventory?.get("item_count") ?: 0} • Total stok: ${inventory?.get("stock_qty") ?: 0}")
            } }
            Button(onClick = onScan, modifier = Modifier.fillMaxWidth()) { Icon(Icons.Default.QrCodeScanner, null); Spacer(Modifier.width(8.dp)); Text("Scan Barcode") }
            val entries = listOf("Data Barang" to "items", "Unit HP / IMEI lookup" to "unit", "Penjualan" to "sales", "Pelanggan" to "customers", "Kas & Bank" to "cash", "Status Sinkronisasi" to "sync", "Pembelian" to "purchases", "Biaya Operasional" to "expenses", "Purchase Order" to "module/Purchase%20Order", "Retur" to "module/Retur", "Garansi" to "module/Garansi", "Laporan" to "module/Laporan")
            entries.forEach { (label, route) -> OutlinedButton(onClick = { onNavigate(route) }, modifier = Modifier.fillMaxWidth()) { Text(label) } }
            if (state.lastBarcode.isNotBlank()) Text("Barcode terakhir: ${state.lastBarcode}")
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun ItemsScreen(state: AppUiState, load: (String) -> Unit, create: (Map<String, Any?>) -> Unit, onBack: () -> Unit) {
    LaunchedEffect(Unit) { load("") }
    var query by remember { mutableStateOf("") }; var add by remember { mutableStateOf(false) }
    var code by remember { mutableStateOf("") }; var name by remember { mutableStateOf("") }; var barcode by remember { mutableStateOf("") }
    var buy by remember { mutableStateOf("0") }; var sell by remember { mutableStateOf("0") }; var stock by remember { mutableStateOf("0") }
    Scaffold(topBar = { TopAppBar(title = { Text("Data Barang") }, navigationIcon = { TextButton(onClick = onBack) { Text("Kembali") } }) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().padding(12.dp)) {
            Row { OutlinedTextField(query, { query = it }, label = { Text("Cari kode/barcode/nama") }, modifier = Modifier.weight(1f)); TextButton(onClick = { load(query) }) { Text("Cari") } }
            OutlinedButton(onClick = { add = !add }, modifier = Modifier.fillMaxWidth()) { Text(if (add) "Tutup form" else "Tambah barang") }
            if (add) {
                OutlinedTextField(code,{code=it},label={Text("Kode barang")},modifier=Modifier.fillMaxWidth())
                OutlinedTextField(name,{name=it},label={Text("Nama barang")},modifier=Modifier.fillMaxWidth())
                OutlinedTextField(barcode,{barcode=it},label={Text("Barcode (opsional)")},modifier=Modifier.fillMaxWidth())
                OutlinedTextField(buy,{buy=it},label={Text("Harga beli")},modifier=Modifier.fillMaxWidth())
                OutlinedTextField(sell,{sell=it},label={Text("Harga jual")},modifier=Modifier.fillMaxWidth())
                OutlinedTextField(stock,{stock=it},label={Text("Stok awal")},modifier=Modifier.fillMaxWidth())
                Button(onClick={ create(mapOf("kode" to code.trim(),"nama" to name.trim(),"barcode" to barcode.trim(),"harga_beli" to (buy.toDoubleOrNull()?:0.0),"harga_jual" to (sell.toDoubleOrNull()?:0.0),"stok" to (stock.toIntOrNull()?:0),"satuan" to "PCS","is_serial" to "N")); add=false },enabled=code.isNotBlank()&&name.isNotBlank()&&!state.isBusy,modifier=Modifier.fillMaxWidth()){Text("Simpan barang")}
            }
            Text(state.message)
            LazyColumn { items(state.items) { item -> Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) { Column(Modifier.padding(12.dp)) { Text("${item["nama"] ?: "-"}", style = MaterialTheme.typography.titleMedium); Text("Kode: ${item["kode"]} • Barcode: ${item["barcode"] ?: "-"}"); Text("Stok: ${item["stok"]} • Harga: ${item["harga_jual"]}") } } } }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun UnitScreen(state: AppUiState, lookup: (String) -> Unit, onScan: () -> Unit, onBack: () -> Unit) {
    var code by remember { mutableStateOf(state.lastBarcode) }
    Scaffold(topBar = { TopAppBar(title = { Text("Unit HP / IMEI") }, navigationIcon = { TextButton(onClick = onBack) { Text("Kembali") } }) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            OutlinedTextField(code, { code = it }, label = { Text("IMEI 1 / IMEI 2 / Serial") }, modifier = Modifier.fillMaxWidth())
            Button(onClick = { lookup(code) }, modifier = Modifier.fillMaxWidth()) { Text("Cari Unit") }
            OutlinedButton(onClick = onScan, modifier = Modifier.fillMaxWidth()) { Text("Scan Barcode / IMEI") }
            state.unit?.forEach { (k,v) -> Text("$k: $v") }
            Text(state.message)
        }
    }
}

private class SaleCartLine(val item: Map<String, Any?>) {
    val imei = mutableStateOf("")
    val qty = mutableIntStateOf(1)
    val price: Double get() = (item["harga_jual"] as? Number)?.toDouble() ?: item["harga_jual"]?.toString()?.toDoubleOrNull() ?: 0.0
    val serial: Boolean get() = item["is_serial"]?.toString() == "Y"
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun SalesScreen(state: AppUiState, load: (String) -> Unit, loadCash: () -> Unit, checkout: (Map<String, Any?>) -> Unit, onScan: () -> Unit, onBack: () -> Unit) {
    val cart = remember { mutableStateListOf<SaleCartLine>() }
    var saleKey by remember { mutableStateOf(UUID.randomUUID().toString()) }
    LaunchedEffect(Unit) { load(""); loadCash() }
    LaunchedEffect(state.lastBarcode) { if (state.lastBarcode.isNotBlank()) load(state.lastBarcode) }
    LaunchedEffect(state.message) { if (state.message.startsWith("Transaksi berhasil")) { cart.clear(); saleKey = UUID.randomUUID().toString() } }
    var query by remember { mutableStateOf("") }
    var discount by remember { mutableStateOf("0") }
    var paid by remember { mutableStateOf("0") }
    var paidManually by remember { mutableStateOf(false) }
    var cashId by remember { mutableStateOf("") }
    var customerId by remember { mutableStateOf("") }
    val total = cart.sumOf { it.price * it.qty.intValue }
    val grand = (total - (discount.toDoubleOrNull() ?: 0.0)).coerceAtLeast(0.0)
    LaunchedEffect(grand) { if (!paidManually) paid = grand.toString() }
    LaunchedEffect(state.cashAccounts) { if (cashId.isBlank() && state.cashAccounts.isNotEmpty()) cashId = state.cashAccounts.first()["id"].toString() }
    Scaffold(topBar = { TopAppBar(title = { Text("Penjualan") }, navigationIcon = { TextButton(onClick = onBack) { Text("Kembali") } }) }) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Cari barang dan tambahkan ke keranjang.", style = MaterialTheme.typography.titleMedium)
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(query, { query = it }, label = { Text("Kode / barcode / nama") }, modifier = Modifier.weight(1f), singleLine = true)
                TextButton(onClick = { load(query) }) { Text("Cari") }
            }
            OutlinedButton(onClick = onScan, modifier = Modifier.fillMaxWidth()) { Text("Scan Barcode") }
            Text("Hasil barang", style = MaterialTheme.typography.titleSmall)
            state.items.take(30).forEach { item ->
                Card(Modifier.fillMaxWidth()) {
                    Row(Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(item["nama"]?.toString() ?: "-", style = MaterialTheme.typography.titleSmall)
                            Text("${item["kode"]} • stok ${item["stok"]} • Rp ${item["harga_jual"]}", style = MaterialTheme.typography.bodySmall)
                        }
                        TextButton(onClick = { cart.add(SaleCartLine(item)) }) { Text("Tambah") }
                    }
                }
            }
            Divider()
            Text("Keranjang (${cart.size})", style = MaterialTheme.typography.titleMedium)
            cart.forEachIndexed { index, line ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(10.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(line.item["nama"]?.toString() ?: "Barang", modifier = Modifier.weight(1f))
                            Text("Rp ${line.price * line.qty.intValue}")
                            TextButton(onClick = { cart.removeAt(index) }) { Text("Hapus") }
                        }
                        if (line.serial) OutlinedTextField(line.imei.value, { line.imei.value = it }, label = { Text("IMEI / serial wajib") }, modifier = Modifier.fillMaxWidth(), singleLine = true)
                        else Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Qty: ${line.qty.intValue}")
                            TextButton(onClick = { if (line.qty.intValue > 1) line.qty.intValue-- }) { Text("−") }
                            TextButton(onClick = { line.qty.intValue++ }) { Text("+") }
                        }
                    }
                }
            }
            Text("Subtotal: Rp $total")
            OutlinedTextField(discount, { discount = it }, label = { Text("Diskon (Rp)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Text("Total: Rp $grand", style = MaterialTheme.typography.titleLarge)
            OutlinedTextField(customerId, { customerId = it }, label = { Text("ID pelanggan (opsional)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Text("Pilih akun kas/bank:")
            state.cashAccounts.forEach { account ->
                FilterChip(selected = cashId == account["id"].toString(), onClick = { cashId = account["id"].toString(); paid = grand.toString(); paidManually = false }, label = { Text("${account["nama"]} • saldo ${account["saldo"]}") })
            }
            OutlinedTextField(cashId, { cashId = it }, label = { Text("ID kas/bank") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(paid, { paid = it; paidManually = true }, label = { Text("Uang diterima") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            Button(onClick = {
                val lines = cart.map { line -> mapOf("barang_id" to ((line.item["id"] as? Number)?.toLong() ?: 0L), "qty" to line.qty.intValue, "harga" to line.price, "imei" to line.imei.value) }
                checkout(mapOf("items" to lines, "diskon" to (discount.toDoubleOrNull() ?: 0.0), "tunai" to (paid.toDoubleOrNull() ?: 0.0), "kas_id" to (cashId.toIntOrNull() ?: 0), "pelanggan_id" to customerId.toLongOrNull(), "idempotency_key" to saleKey))
            }, enabled = cart.isNotEmpty() && cashId.toIntOrNull() != null && paid.toDoubleOrNull() != null && cart.all { !it.serial || it.imei.value.isNotBlank() } && !state.isBusy, modifier = Modifier.fillMaxWidth()) { Text(if (state.isBusy) "Memproses…" else "Simpan Penjualan") }
            Text(state.message)
            Text("Catatan: endpoint saat ini mendukung penjualan tunai/lunas. Penjualan kredit, pembayaran sebagian, dan pemilihan beberapa IMEI per baris perlu tahap lanjutan.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun CustomersScreen(state: AppUiState, load: (String) -> Unit, create: (Map<String, Any?>) -> Unit, onBack: () -> Unit) {
    LaunchedEffect(Unit) { load("") }
    var q by remember { mutableStateOf("") }; var add by remember { mutableStateOf(false) }
    var code by remember { mutableStateOf("") }; var name by remember { mutableStateOf("") }; var phone by remember { mutableStateOf("") }; var address by remember { mutableStateOf("") }
    Scaffold(topBar={ TopAppBar(title={ Text("Pelanggan") }, navigationIcon={ TextButton(onClick=onBack){Text("Kembali")} }) }) { pad ->
        Column(Modifier.padding(pad).padding(12.dp)) {
            Row { OutlinedTextField(q,{q=it},label={Text("Cari pelanggan")},modifier=Modifier.weight(1f)); TextButton(onClick={load(q)}) {Text("Cari")} }
            OutlinedButton(onClick={add=!add},modifier=Modifier.fillMaxWidth()){Text(if(add)"Tutup form" else "Tambah pelanggan")}
            if(add){ OutlinedTextField(code,{code=it},label={Text("Kode")},modifier=Modifier.fillMaxWidth()); OutlinedTextField(name,{name=it},label={Text("Nama")},modifier=Modifier.fillMaxWidth()); OutlinedTextField(phone,{phone=it},label={Text("Telepon")},modifier=Modifier.fillMaxWidth()); OutlinedTextField(address,{address=it},label={Text("Alamat")},modifier=Modifier.fillMaxWidth()); Button(onClick={create(mapOf("kode" to code.trim(),"nama" to name.trim(),"telepon" to phone,"alamat" to address));add=false},enabled=code.isNotBlank()&&name.isNotBlank()&&!state.isBusy,modifier=Modifier.fillMaxWidth()){Text("Simpan pelanggan")} }
            Text(state.message)
            LazyColumn { items(state.customers) { c -> ListItem(headlineContent={Text(c["nama"]?.toString() ?: "-")}, supportingContent={Text("${c["kode"]} • ${c["telepon"]} • Piutang ${c["saldo_piutang"]}")}) } }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun CashScreen(state: AppUiState, load: () -> Unit, mutate: (Map<String, Any?>) -> Unit, onBack: () -> Unit) {
    LaunchedEffect(Unit) { load() }
    var cashId by remember { mutableStateOf("") }; var kind by remember { mutableStateOf("masuk") }; var amount by remember { mutableStateOf("") }; var note by remember { mutableStateOf("") }
    Scaffold(topBar={ TopAppBar(title={Text("Kas & Bank")}, navigationIcon={TextButton(onClick=onBack){Text("Kembali")}}) }) { pad ->
        Column(Modifier.padding(pad).padding(12.dp), verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text("Saldo akun",style=MaterialTheme.typography.titleMedium)
            state.cashAccounts.forEach { c -> ListItem(headlineContent={Text(c["nama"]?.toString() ?: "-")}, supportingContent={Text("${c["kode"]} • Saldo: ${c["saldo"]}")}) }
            Text("Mutasi kas/bank",style=MaterialTheme.typography.titleMedium)
            state.cashAccounts.forEach { c -> FilterChip(selected=cashId==c["id"].toString(),onClick={cashId=c["id"].toString()},label={Text(c["nama"].toString())}) }
            Row { FilterChip(selected=kind=="masuk",onClick={kind="masuk"},label={Text("Masuk")}); Spacer(Modifier.width(8.dp)); FilterChip(selected=kind=="keluar",onClick={kind="keluar"},label={Text("Keluar")}) }
            OutlinedTextField(amount,{amount=it},label={Text("Jumlah")},modifier=Modifier.fillMaxWidth())
            OutlinedTextField(note,{note=it},label={Text("Keterangan")},modifier=Modifier.fillMaxWidth())
            Button(onClick={mutate(mapOf("kas_id" to (cashId.toIntOrNull()?:0),"tipe" to kind,"jumlah" to (amount.toDoubleOrNull()?:0.0),"keterangan" to note));amount="";note=""},enabled=cashId.toIntOrNull()!=null&&(amount.toDoubleOrNull()?:0.0)>0&&!state.isBusy,modifier=Modifier.fillMaxWidth()){Text("Simpan mutasi")}
            Text(state.message)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun PurchaseScreen(state: AppUiState, loadItems:(String)->Unit, loadSuppliers:()->Unit, loadCash:()->Unit, submit:(Map<String,Any?>)->Unit, onBack:()->Unit) {
    LaunchedEffect(Unit){loadItems("");loadSuppliers();loadCash()}
    var supplierId by remember{mutableStateOf("")};var itemId by remember{mutableStateOf("")};var qty by remember{mutableStateOf("1")};var price by remember{mutableStateOf("0")};var paid by remember{mutableStateOf("0")};var cashId by remember{mutableStateOf("")};var imei by remember{mutableStateOf("")};var query by remember{mutableStateOf("")}
    Scaffold(topBar={TopAppBar(title={Text("Pembelian Barang")},navigationIcon={TextButton(onClick=onBack){Text("Kembali")}})}){pad->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
            Text("Supplier");state.suppliers.forEach{sp->FilterChip(selected=supplierId==sp["id"].toString(),onClick={supplierId=sp["id"].toString()},label={Text(sp["nama"].toString())})}
            OutlinedTextField(query,{query=it},label={Text("Cari barang")},modifier=Modifier.fillMaxWidth());TextButton(onClick={loadItems(query)}){Text("Cari barang")}
            state.items.take(30).forEach{itx->TextButton(onClick={itemId=itx["id"].toString();price=itx["harga_beli"]?.toString()?:"0"}){Text("${itx["nama"]} • ID ${itx["id"]} • stok ${itx["stok"]}")}}
            OutlinedTextField(itemId,{itemId=it},label={Text("ID barang terpilih")},modifier=Modifier.fillMaxWidth())
            OutlinedTextField(qty,{qty=it},label={Text("Qty")},modifier=Modifier.fillMaxWidth());OutlinedTextField(price,{price=it},label={Text("Harga beli/unit")},modifier=Modifier.fillMaxWidth())
            OutlinedTextField(imei,{imei=it},label={Text("IMEI (wajib jika barang HP serial, satu unit)")},modifier=Modifier.fillMaxWidth())
            Text("Akun pembayaran");state.cashAccounts.forEach{a->FilterChip(selected=cashId==a["id"].toString(),onClick={cashId=a["id"].toString()},label={Text(a["nama"].toString())})}
            OutlinedTextField(paid,{paid=it},label={Text("Dibayar (sisa menjadi hutang supplier)")},modifier=Modifier.fillMaxWidth())
            Button(onClick={
                val line: MutableMap<String, Any?> = mutableMapOf(
                    "barang_id" to (itemId.toLongOrNull() ?: 0L),
                    "qty" to (qty.toIntOrNull() ?: 0),
                    "harga" to (price.toDoubleOrNull() ?: 0.0)
                )
                if (imei.isNotBlank()) line["units"] = listOf(mapOf<String, Any?>("imei" to imei))
                val purchasePayload: Map<String, Any?> = mapOf(
                    "supplier_id" to (supplierId.toIntOrNull() ?: 0),
                    "items" to listOf(line),
                    "dibayar" to (paid.toDoubleOrNull() ?: 0.0),
                    "kas_id" to (cashId.toIntOrNull() ?: 0)
                )
                submit(purchasePayload)
                imei = ""
            },enabled=supplierId.toIntOrNull()!=null&&itemId.toLongOrNull()!=null&&(qty.toIntOrNull()?:0)>0&&(price.toDoubleOrNull()?:-1.0)>=0&&(paid.toDoubleOrNull()?:-1.0)>=0&&!state.isBusy,modifier=Modifier.fillMaxWidth()){Text("Simpan pembelian")}
            Text("Form ini membuat satu baris barang per transaksi. Untuk unit serial, masukkan satu IMEI dan qty 1.")
            Text(state.message)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun ExpenseScreen(state:AppUiState,loadCash:()->Unit,submit:(Map<String,Any?>)->Unit,onBack:()->Unit){
    LaunchedEffect(Unit){loadCash()};var cashId by remember{mutableStateOf("")};var category by remember{mutableStateOf("")};var desc by remember{mutableStateOf("")};var amount by remember{mutableStateOf("")}
    Scaffold(topBar={TopAppBar(title={Text("Biaya Operasional")},navigationIcon={TextButton(onClick=onBack){Text("Kembali")}})}){pad->Column(Modifier.padding(pad).padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
        state.cashAccounts.forEach{a->FilterChip(selected=cashId==a["id"].toString(),onClick={cashId=a["id"].toString()},label={Text("${a["nama"]} • ${a["saldo"]}")})}
        OutlinedTextField(category,{category=it},label={Text("Kategori biaya")},modifier=Modifier.fillMaxWidth());OutlinedTextField(desc,{desc=it},label={Text("Keterangan")},modifier=Modifier.fillMaxWidth());OutlinedTextField(amount,{amount=it},label={Text("Jumlah")},modifier=Modifier.fillMaxWidth())
        Button(onClick={submit(mapOf("kas_id" to (cashId.toIntOrNull()?:0),"kategori" to category,"keterangan" to desc,"jumlah" to (amount.toDoubleOrNull()?:0.0)));amount=""},enabled=cashId.toIntOrNull()!=null&&category.isNotBlank()&&desc.isNotBlank()&&(amount.toDoubleOrNull()?:0.0)>0&&!state.isBusy,modifier=Modifier.fillMaxWidth()){Text("Simpan biaya")};Text(state.message)
    }}
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun SyncScreen(state: AppUiState, refresh: () -> Unit, sync: () -> Unit, onBack: () -> Unit) {
    Scaffold(topBar={ TopAppBar(title={Text("Status Sinkronisasi")}, navigationIcon={TextButton(onClick=onBack){Text("Kembali")}}) }) { pad ->
        Column(Modifier.padding(pad).padding(16.dp), verticalArrangement=Arrangement.spacedBy(8.dp)) {
            Text("Cursor server after_id: ${state.cursor}")
            Text("Operasi lokal: ${state.queue.size} • Event tersimpan lokal: ${state.inboxCount}")
            Row { Button(onClick=refresh){Text("Refresh antrean")}; Spacer(Modifier.width(8.dp)); Button(onClick=sync){Text("Sinkronkan event") } }
            LazyColumn { items(state.queue) { row -> ListItem(headlineContent={Text("${row.module} • ${row.action}")}, supportingContent={Text("${row.status} • retry ${row.retryCount} • ${row.lastError ?: row.operationId}")}) } }
            Text(state.message)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun SettingsScreen(server: String, token: String, busy: Boolean, message: String, onBack: () -> Unit, onSave: (String, String) -> Unit, onCheck: () -> Unit) {
    var serverDraft by remember(server) { mutableStateOf(server) }; var tokenDraft by remember(token) { mutableStateOf(token) }
    Scaffold(topBar={TopAppBar(title={Text("Pengaturan Server")},navigationIcon={TextButton(onClick=onBack){Text("Kembali")}})}) { pad ->
        Column(Modifier.padding(pad).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
            OutlinedTextField(serverDraft,{serverDraft=it},label={Text("URL HTTPS server")},placeholder={Text("https://pos.toko.id/")},singleLine=true,modifier=Modifier.fillMaxWidth())
            OutlinedTextField(tokenDraft,{tokenDraft=it},label={Text("Token perangkat")},visualTransformation=PasswordVisualTransformation(),singleLine=true,modifier=Modifier.fillMaxWidth())
            Text("Token tersimpan terenkripsi menggunakan Android Keystore. HTTP/cleartext dimatikan.")
            Button(onClick={onSave(serverDraft,tokenDraft)},enabled=!busy,modifier=Modifier.fillMaxWidth()){Text("Simpan & uji koneksi")}
            OutlinedButton(onClick=onCheck,enabled=!busy,modifier=Modifier.fillMaxWidth()){Text("Uji health")}
            Text(message)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable private fun ModuleScreen(title: String, onBack: () -> Unit) {
    Scaffold(topBar={TopAppBar(title={Text(title)},navigationIcon={TextButton(onClick=onBack){Text("Kembali")}})}) { pad ->
        Column(Modifier.padding(pad).padding(20.dp)) { Text(title,style=MaterialTheme.typography.headlineSmall); Text("Modul ini masih dalam tahap integrasi API dan formulir transaksi. Jangan gunakan untuk transaksi produksi sebelum status modul dinyatakan siap.") }
    }
}
