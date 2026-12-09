//Variáveis globais do jogo
var placarfinal = 0;

//Execultado quando a página for carregada
window.onload = function () { 
    //configuração inicial do Phaser
    var config = {
        type: Phaser.AUTO,
        width: 800,
        height: 600,
        physics: {
            default: 'arcade',
            arcade: {
                gravity: { y: 300 },
            debug: true
            }
        }
    }

    //cria o jogo
    const game = new Phaser.Game(config);

    // Adiciona as cenas ao jogo
    game.scene.add('TelaInicial', TelaInicial);
    game.scene.add('TelaJogo', TelaJogo); 
    game.scene.add('TelaGameOver', TelaGameOver); 


    //Definindo que o jogo deve iniciar pela 'TelaInicial'
    game.scene.start('TelaInicial');

}
