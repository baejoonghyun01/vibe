// 필터 버튼: 누르면 그 분류의 카드만 보이게 하고, 아래 건수도 바꾼다.
// HTML은 버튼과 카드(data-cat), CSS는 숨김(.hidden)과 선택된 버튼(.active) 모양,
// JavaScript는 '언제(클릭하면) 무엇을(클래스를 붙이고 떼기)' 할지를 맡는다.

const buttons = document.querySelectorAll(".filters button");
const cards = document.querySelectorAll("#notice-list .card");
const count = document.querySelector("#count");

function showCategory(cat) {
  let shown = 0;

  cards.forEach((card) => {
    const match = cat === "전체" || card.dataset.cat === cat;
    card.classList.toggle("hidden", !match); // 분류가 다르면 hidden을 붙여 숨김
    if (match) shown++;
  });

  buttons.forEach((button) => {
    button.classList.toggle("active", button.dataset.cat === cat); // 누른 버튼만 active
  });

  count.textContent = cat === "전체" ? `공지 ${shown}건` : `${cat} 공지 ${shown}건`;
}

buttons.forEach((button) => {
  button.addEventListener("click", () => showCategory(button.dataset.cat));
});

showCategory("전체"); // 처음에는 전체 보기, 건수도 카드 수에 맞춰 다시 셈
