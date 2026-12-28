public static class Pricing
{
    public static int Due(int cents, string promo)
    {
        if (cents < 1000)
            return cents;
        return WithCoupon(cents, promo);
    }

    private static int WithCoupon(int cents, string promo)
    {
        return promo?.Trim() == "SAVE10" ? cents - 1000 : cents;
    }
}
