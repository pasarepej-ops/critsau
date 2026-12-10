using UnityEngine;
using UnityEngine.UI;

public class HotbarUI : MonoBehaviour
{
    public Image[] slots;
    public Color selectedColor = Color.yellow;
    public Color normalColor = Color.white;

    private BlockPlacer blockPlacer;

    void Start()
    {
        blockPlacer = FindObjectOfType<BlockPlacer>();
    }

    void Update()
    {
        UpdateSelection();
    }

    void UpdateSelection()
    {
        for (int i = 0; i < slots.Length; i++)
        {
            if (i == blockPlacer.GetSelectedBlock())
                slots[i].color = selectedColor;
            else
                slots[i].color = normalColor;
        }
    }
}