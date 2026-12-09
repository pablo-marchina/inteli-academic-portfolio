//Define a classe da cena 
class TelaInicial extends Phaser.Scene {
    constructor() {
        super({ key: 'TelaInicial' });
    }
    
    preload() {

        this.load.image('logo', 'assets/logo.png');
    }

    create() {

        this.add.image(400, 500, 'logo').setScale(0.5);
        
        // Título
        this.add.text(400, 80, 'Hard Trial', { fontSize:'36px', color:'#ffee00' }).setOrigin(0.5);

        // Como jogar (fiz em lista)
        const comoJoga = [
            'Use as setas para se mover ou A,S,D',
            'Apertar a seta para cima ou o W fará você pular',
            'Aperte com o botão do mouse para atirar',
            'Mate inimigos para ganhar pontos',
            'Se um inimigo tocar em você, você irá perder vida',
            'Tente ganhar o máximo de pontos possíveis'
        ];

        // Colocando as instruções do display com um for loop
        for (var i = 0; i < comoJoga.length; i++) {

        this.add.text(400, 130 + i*28, comoJoga[i], { fontSize:'18px', color:'#dddddd' }).setOrigin(0.5);
        }

        this.add.text(400, 320, 'Aperte ESPAÇO para começar', { fontSize:'22px', color:'#ffcc66' }).setOrigin(0.5);
    
        this.input.keyboard.on('keydown-SPACE', function() {
            // Começar a tela do jogo
            this.scene.start('TelaJogo');
        }, this);
    }
};