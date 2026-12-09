class TelaGameOver extends Phaser.Scene {

    constructor() {
        super({ key: 'TelaGameOver' });
    }

    create() {

        // Pegando pontuação final
        let finalScore = this.registry.get('finalScore');

        // Texto game over
        this.add.text(400, 200, 'GAME OVER', {
            fontSize: '64px',
            fill: '#ff0000',
            fontStyle: 'bold'
        }).setOrigin(0.5);

        // Texto pontuação
        this.add.text(400, 300, 'Pontuação: ' + finalScore, {
            fontSize: '32px',
            fill: '#ffffff'
        }).setOrigin(0.5);

        // Texto reiniciar
        let restartText = this.add.text(400, 400, 'Clique ESPAÇO para reiniciar', {
            fontSize: '24px',
            fill: '#ffff00'
        }).setOrigin(0.5);

        // Apertar a tecla de espaço para reiniciar
        this.input.keyboard.on('keydown-SPACE', () => {

            this.scene.start('TelaJogo');

        });

        // Efeito piscando
        this.tweens.add({
            targets: restartText,
            alpha: 0.3,
            duration: 800,
            yoyo: true,
            repeat: -1
        });

    }
}