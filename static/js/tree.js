// Search functionality
const searchInput = document.getElementById("search-input");
const treeList = document.querySelector(".tree-list");

searchInput.addEventListener("input", function () {
  const searchTerm = this.value.toLowerCase();
  const noteItems = treeList.querySelectorAll("li");

  noteItems.forEach(function (item) {
    const noteTitle = item.querySelector("a").textContent.toLowerCase();
    if (noteTitle.includes(searchTerm)) {
      item.style.display = "block";
    } else {
      item.style.display = "none";
    }
  });
});
