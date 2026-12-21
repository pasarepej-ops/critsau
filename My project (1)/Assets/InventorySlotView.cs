using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class InventorySlotView : MonoBehaviour, IPointerClickHandler
{
    public int slotIndex;
    public Image frame;
    public Image icon;
    public Text nameLabel;
    public Text countLabel;

    public void Bind(int index, Image frameImage, Image iconImage, Text nameText, Text countText)
    {
        slotIndex = index;
        frame = frameImage;
        icon = iconImage;
        nameLabel = nameText;
        countLabel = countText;
        Refresh();
    }

    public void Refresh()
    {
        Inventory inventory = Inventory.Instance;
        GameObject prefab = inventory != null ? inventory.GetPrefab(slotIndex) : null;
        int count = inventory != null ? inventory.GetCount(slotIndex) : 0;
        bool filled = prefab != null && count > 0;

        if (icon != null)
        {
            if (filled)
                icon.color = Inventory.PrefabColor(prefab);
            else if (Inventory.IsArmorSlot(slotIndex))
                icon.color = new Color(0.16f, 0.28f, 0.52f, 1f);
            else if (Inventory.IsOutputSlot(slotIndex))
                icon.color = new Color(0.18f, 0.18f, 0.16f, 1f);
            else
                icon.color = Inventory.PrefabColor(null);
            icon.enabled = true;
        }

        if (nameLabel != null)
            nameLabel.text = filled ? Inventory.PrefabLabel(prefab) : "";

        if (countLabel != null)
            countLabel.text = filled ? count.ToString() : "";
    }

    public void OnPointerClick(PointerEventData eventData)
    {
        if (!Inventory.IsOpen || Inventory.Instance == null) return;
        if (eventData.button != PointerEventData.InputButton.Left
            && eventData.button != PointerEventData.InputButton.Right)
            return;

        GameObject hit = eventData.pointerCurrentRaycast.gameObject;
        if (hit != null)
        {
            InventorySlotView hitSlot = hit.GetComponentInParent<InventorySlotView>();
            if (hitSlot != null && hitSlot != this)
                return;
        }

        bool right = eventData.button == PointerEventData.InputButton.Right;
        Inventory.Instance.HandleSlotClick(slotIndex, right);
        RefreshAll();
    }

    public static void RefreshAll()
    {
        InventorySlotView[] views = FindObjectsByType<InventorySlotView>(FindObjectsSortMode.None);
        for (int i = 0; i < views.Length; i++)
        {
            if (views[i] != null)
                views[i].Refresh();
        }
    }
}
