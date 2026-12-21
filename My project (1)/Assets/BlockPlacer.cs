using UnityEngine;

public class BlockPlacer : MonoBehaviour
{
    public const int SlotCount = 9;

    public GameObject[] blockPrefabs;
    public float placeDistance = 5f;
    private int selectedBlock = 0;

    void Update()
    {
        // Клавіші 1-9 (і цифри на нампаді). Alpha1..9 і Keypad1..9 йдуть підряд.
        bool pickedByKey = false;
        for (int i = 0; i < SlotCount; i++)
        {
            if (Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1 + i))
                || Input.GetKeyDown((KeyCode)((int)KeyCode.Keypad1 + i)))
            {
                selectedBlock = i;
                pickedByKey = true;
            }
        }

        if (Inventory.IsOpen) return;

        // Коліщатко: вгору — слот лівіше, вниз — правіше, з зацикленням.
        if (!pickedByKey)
        {
            float scroll = ReadScroll();
            if (scroll > 0.01f)
                StepSelection(-1);
            else if (scroll < -0.01f)
                StepSelection(1);
        }

        if (Input.GetMouseButtonDown(0))
        {
            PlaceBlock();
        }

        if (Input.GetMouseButtonDown(1))
        {
            BreakBlock();
        }
    }

    void StepSelection(int delta)
    {
        selectedBlock += delta;
        if (selectedBlock < 0)
            selectedBlock = SlotCount - 1;
        else if (selectedBlock >= SlotCount)
            selectedBlock = 0;
    }

    // Старий Input Manager. Якщо вісь мовчить — запасний mouseScrollDelta.
    float ReadScroll()
    {
        float scroll = Input.GetAxis("Mouse ScrollWheel");
        if (Mathf.Abs(scroll) < 0.01f)
            scroll = Input.mouseScrollDelta.y;
        return scroll;
    }

    void PlaceBlock()
    {
        GameObject prefab = GetSelectedPrefab();
        if (prefab == null) return;

        Camera cam = Camera.main;
        if (cam == null) return;

        Ray ray = cam.ScreenPointToRay(new Vector3(Screen.width / 2, Screen.height / 2));
        RaycastHit hit;

        if (Physics.Raycast(ray, out hit, placeDistance))
        {
            Vector3 placePos = hit.point + hit.normal * 0.5f;
            placePos = new Vector3(Mathf.Round(placePos.x), Mathf.Round(placePos.y), Mathf.Round(placePos.z));

            Instantiate(prefab, placePos, Quaternion.identity);

            if (Inventory.Instance != null)
                Inventory.Instance.ConsumeHotbar(selectedBlock, 1);
        }
    }

    void BreakBlock()
    {
        Camera cam = Camera.main;
        if (cam == null) return;

        Ray ray = cam.ScreenPointToRay(new Vector3(Screen.width / 2, Screen.height / 2));
        RaycastHit hit;

        if (Physics.Raycast(ray, out hit, placeDistance))
        {
            if (hit.collider.gameObject.CompareTag("Block"))
            {
                GameObject broken = hit.collider.gameObject;
                Inventory inventory = Inventory.Instance;
                GameObject prefab = inventory != null ? inventory.FindPrefabForBlock(broken) : null;

                if (inventory != null && prefab != null && !inventory.CanAdd(prefab, 1))
                    return;

                if (inventory != null && prefab != null)
                    inventory.TryAdd(prefab, 1);

                Destroy(broken);
            }
        }
    }

    public int GetSelectedBlock()
    {
        return selectedBlock;
    }

    public GameObject GetPrefabForSlot(int index)
    {
        if (Inventory.Instance != null)
            return Inventory.Instance.GetHotbarPrefab(index);

        if (blockPrefabs == null) return null;
        if (index < 0 || index >= blockPrefabs.Length) return null;
        return blockPrefabs[index];
    }

    GameObject GetSelectedPrefab()
    {
        if (Inventory.Instance != null)
        {
            if (Inventory.Instance.GetHotbarCount(selectedBlock) <= 0) return null;
            return Inventory.Instance.GetHotbarPrefab(selectedBlock);
        }

        return GetPrefabForSlot(selectedBlock);
    }
}
