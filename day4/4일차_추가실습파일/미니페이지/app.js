// 필터 버튼 동작은 아직 만들어지지 않았습니다.
// 추가 실습 4에서 Claude에게 요청해 완성해 보세요.

const buttons = document.querySelectorAll(".filters button");

buttons.forEach((button) => {
  button.addEventListener("click", () => {
    console.log(button.dataset.cat + " 버튼을 눌렀습니다");
  });
});
