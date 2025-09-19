import { addCampaign } from './campaigns.js';
import { addAd } from './ads.js';
import { openModal, closeModal } from './modals.js';

document.addEventListener('DOMContentLoaded', function () {
    const campaignsDiv = document.getElementById('campaigns');
    const addCampaignButton = document.getElementById('addCampaign');
    const adTemplate = document.getElementById('adTemplate');

    // Configurar evento para o botão "Adicionar Campanha"
    if (addCampaignButton) {
        addCampaignButton.addEventListener('click', function () {
            const campaignCount = campaignsDiv.children.length;
            const campaignDiv = addCampaign(campaignsDiv, campaignCount);

            // Adicionar funcionalidade ao botão "Adicionar Anúncio"
            campaignDiv.querySelector('.addAd').addEventListener('click', function () {
                const mode = campaignDiv.querySelector('input[name^="mode-"]:checked');
                if (!mode) {
                    alert('Por favor, selecione um modo para a campanha antes de adicionar anúncios.');
                    return;
                }

                const adContainer = campaignDiv.querySelector('.adContainer');
                addAd(adContainer, adTemplate, mode.value);
            });

            // Adicionar funcionalidade ao botão "Remover Campanha"
            const removeBtn = campaignDiv.querySelector('.removeCampaign');
            removeBtn.addEventListener('click', function() {
                if (confirm('Tem certeza de que deseja remover esta campanha?')) {
                    campaignDiv.remove();
                }
            });

            // Adicionar opções de cor de fundo
            // addBgColorRadios(campaignDiv, campaignCount); // REMOVA ou comente esta linha
        });
    }

    function showEmptyLabel() {
        if (campaignsDiv.children.length === 0) {
            if (!campaignsDiv.querySelector('.empty-campaign-label')) {
                const label = document.createElement('p');
                label.className = 'empty-campaign-label';
                label.textContent = 'Nenhuma campanha criada.';
                label.style.color = '#24A8AD';
                label.style.textAlign = 'center';
                campaignsDiv.appendChild(label);
            }
        } else {
            const label = campaignsDiv.querySelector('.empty-campaign-label');
            if (label) label.remove();
        }
    }

    showEmptyLabel();

    // Sempre que adicionar ou remover campanha, chame showEmptyLabel()
    // Exemplo ao adicionar campanha:
    if (addCampaignButton) {
        addCampaignButton.addEventListener('click', function () {
            // ...código para adicionar campanha...
            showEmptyLabel();
        });
    }

    // Exemplo ao remover campanha:
    campaignsDiv.addEventListener('click', function (e) {
        if (e.target.classList.contains('removeCampaign')) {
            setTimeout(showEmptyLabel, 100); // Aguarda remoção do DOM
        }
    });
});

// Função para adicionar os botões de cor para faixa em cada campanha
// TODO: Implemente esta função corretamente dentro do escopo adequado
/*
const cameraMessageInput = campaignDiv.querySelector('input[name="cameraMessage"]');
if (cameraMessageInput) {
    cameraMessageInput.classList.add('camera-message-input');
    bgColorDiv.appendChild(cameraMessageInput);
}

const cameraMessageDiv = campaignDiv.querySelector('.camera-message');
if (cameraMessageDiv && cameraMessageDiv.parentNode) {
    cameraMessageDiv.parentNode.insertBefore(bgColorDiv, cameraMessageDiv.nextSibling);
} else {
    campaignDiv.appendChild(bgColorDiv);
}
*/


export function openViewMediaModal(mediaFiles) {
    const modal = document.getElementById('viewMediaModal');
    modal.style.display = 'block';

    // Chamar a lógica de preview com base no modo selecionado
    handlePreview(mediaFiles);
}

export function closeViewMediaModal() {
    const modal = document.getElementById('viewMediaModal');
    modal.style.display = 'none';
}

// Tornar a função acessível globalmente
window.closeViewMediaModal = closeViewMediaModal;



