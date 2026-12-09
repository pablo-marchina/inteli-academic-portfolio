var idade1 = 45
var idade2 = 17

if ((idade1 > 16 && idade1 < 18) || idade1 > 70) {
    console.log('Eleitor 1: ' + idade1 + ' anos = Voto facultativo')
}
else if (idade1 < 16) {
    console.log('Eleitor 1: ' + idade1 + ' anos = Não pode votar')
}
else {
    console.log('Eleitor 1: ' + idade1 + ' anos = Voto obrigatório')
}

if ((idade2 > 16 && idade2 < 18) || idade2 > 70) {
    console.log('Eleitor 2: ' + idade2 + ' anos = Voto facultativo')
}
else if (idade2 < 16) {
    console.log('Eleitor 2: ' + idade2 + ' anos = Não pode votar')
}
else {
    console.log('Eleitor 2: ' + idade2 + ' anos = Voto obrigatório')
}