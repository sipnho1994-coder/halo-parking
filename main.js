document.addEventListener("DOMContentLoaded", function() {
  const form = document.getElementById("formAdd");
  const btnAdd = document.getElementById("btnAdd");
  const tbl = document.getElementById("tblParked").getElementsByTagName("tbody")[0];
  const status = document.getElementById("status");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const plate = document.getElementById("plate").value.trim();
    const owner = document.getElementById("owner").value.trim();
    const vehicle_type = document.getElementById("vehicle_type").value;
    if (!plate) {
      alert("Vui lòng nhập biển số");
      return;
    }
    try {
      const resp = await axios.post("/api/add", { plate, owner, vehicle_type });
      if (resp.data.ok) {
        status.textContent = `Đã thêm ${resp.data.plate} lúc ${resp.data.entry_time}`;
        // reload list
        loadList();
        form.reset();
      } else {
        alert(resp.data.error || "Lỗi");
      }
    } catch (err) {
      alert(err.response?.data?.error || "Lỗi server");
    }
  });

  async function loadList(){
    try {
      const r = await axios.get("/api/list");
      if (!r.data.ok) return;
      tbl.innerHTML = "";
      for (const row of r.data.rows) {
        const tr = document.createElement("tr");
        tr.setAttribute("data-id", row.id);
        tr.innerHTML = `
          <td>${row.id}</td>
          <td>${row.plate}</td>
          <td>${row.owner||""}</td>
          <td>${row.vehicle_type}</td>
          <td>${row.entry_time}</td>
          <td><button class="btn btn-sm btn-success btn-exit">Cho ra</button></td>
        `;
        tbl.appendChild(tr);
      }
      // attach listeners
      document.querySelectorAll(".btn-exit").forEach(btn => {
        btn.onclick = onExitClick;
      });
      status.textContent = `Cập nhật: ${r.data.rows.length} xe đang gửi`;
    } catch (e) {
      console.error(e);
      status.textContent = "Không load được danh sách.";
    }
  }

  async function onExitClick(e){
    const tr = e.target.closest("tr");
    const id = tr.getAttribute("data-id");
    if (!confirm("Bạn có chắc muốn cho xe này ra?")) return;
    try {
      const resp = await axios.post("/api/exit", { id: id });
      if (resp.data.ok) {
        status.textContent = `Đã cho ra ${resp.data.plate}. Phí: ${resp.data.fee} VND`;
        // Mở popup ngoài màn hình để hiển thị hóa đơn
        const historyId = resp.data.history_id;
        // mở cửa sổ nhỏ (popup) tới route /receipt/<id>
        const w = window.open(`/receipt/${historyId}`, "_blank", "width=420,height=520");
        if (!w) {
          // Nếu popup bị chặn: fallback mở tab mới
          window.location.href = `/receipt/${historyId}`;
        }
        // Reload bảng
        loadList();
      } else {
        alert(resp.data.error || "Lỗi khi cho xe ra");
      }
    } catch (err) {
      alert(err.response?.data?.error || "Lỗi server khi cho xe ra");
    }
  }

  // initial load
  loadList();
});
